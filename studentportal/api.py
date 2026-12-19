import datetime
from collections import OrderedDict
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import only
from accounts.views import make_temporary_password
from announcements.models import Announcement
from attendance import service as att
from attendance.models import SessionMark
from academics.models import SubjectResult
from conduct.models import Offence
from fees.models import Invoice, InvoiceLine
from fees.services import annotate_paid
from library.api import loan_dict
from library.models import Loan
from lms.models import Course
from lms import service as lms_service
from payments import service as pay_service
from payments.models import PaymentAttempt
from schoolsetup.models import SchoolProfile, profile_dict
from students.models import Student
from tenancy.viewsets import parse_uuid

STUDENT = ("STUDENT",)


def me_student(request):
    st = Student.objects.select_related("school_class").filter(user_id=request.user.id).first()
    if st is None:
        raise NotFound("No student record is linked to this login.")
    return st


def invoice_out(inv):
    lines = list(inv.lines.all())
    paid = inv.payments.filter(is_void=False).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    return {"id": str(inv.id), "number": inv.number, "term": inv.term.name, "issuedOn": inv.issued_on,
            "total": float(inv.total), "paid": float(paid), "balance": float(inv.total - paid),
            "lines": [{"description": l.description, "amount": float(l.amount), "kind": l.kind} for l in lines],
            "mandatoryTotal": float(sum((l.amount for l in lines if l.kind == "MANDATORY"), Decimal("0"))),
            "optionalTotal": float(sum((l.amount for l in lines if l.kind == "OPTIONAL"), Decimal("0")))}


class StudentLoginView(APIView):
    """The school creates a student's login. The student changes the temporary password at first sign-in."""
    permission_classes = [only("ADMIN", "HEADMASTER")]

    def post(self, request, pk):
        st = Student.objects.filter(id=pk).first()
        if st is None:
            raise NotFound()
        if st.user_id:
            raise ValidationError({"detail": "This student already has a login."})
        email = str(request.data.get("email") or "").strip().lower()
        if not email:
            raise ValidationError({"email": "Give the email the student will sign in with."})
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({"email": "That email is already in use. Use a different one."})
        temp = make_temporary_password()
        u = User(email=email, full_name=f"{st.first_name} {st.last_name}", role="STUDENT", is_enabled=True)
        u.set_password(temp)
        u.must_change_password = True
        u.save()
        st.user = u
        st.save(update_fields=["user"])
        return Response({"loginEmail": email, "temporaryPassword": temp, "note": "Give these to the student now. The temporary password is shown once."}, status=201)


class MeView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        p = profile_dict(SchoolProfile.objects.get_or_create()[0])
        from tenancy.models import Tenant
        slug = Tenant.objects.filter(id=request.user.tenant_id).values_list("slug", flat=True).first() or ""
        return Response({"siteSlug": slug, "name": f"{st.first_name} {st.last_name}", "admissionNo": st.admission_no,
                         "className": st.school_class.name if st.school_class_id else None,
                         "billingPeriod": p["billingPeriodLabel"], "schoolType": p["schoolType"]})


class SummaryView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        invs = annotate_paid(Invoice.objects.filter(student=st))
        balance = sum((i.total - i.paid for i in invs), Decimal("0"))
        results = SubjectResult.objects.filter(student=st, status="APPROVED").exclude(score=None)
        avg = round(float(sum((r.score for r in results), Decimal("0")) / len(results)), 1) if results else None
        ann = Announcement.objects.filter(
            Q(audience__in=["EVERYONE", "ALL_STUDENTS"]) | Q(audience="CLASS", school_class_id=st.school_class_id)).count()
        return Response({"balance": float(balance), "attendancePct": att.attendance_rate(st, kind="REGISTER"),
                         "resultsAverage": avg, "booksOut": Loan.objects.filter(borrower_student=st, returned_on__isnull=True).count(),
                         "announcements": ann,
                         "learningCourses": Course.objects.filter(school_class_id=st.school_class_id, published=True).count()})


class ResultsView(APIView):
    """Students see approved results only, the same rule parents follow."""
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        groups = OrderedDict()
        rows = SubjectResult.objects.filter(student=st, status="APPROVED").select_related("subject", "term").order_by("-term__start_date", "subject__name")
        for r in rows:
            g = groups.setdefault(str(r.term_id), {"termName": r.term.name, "rows": [], "scores": []})
            g["rows"].append({"subject": r.subject.name, "score": float(r.score), "comment": r.comment})
            g["scores"].append(float(r.score))
        out = []
        for g in groups.values():
            sc = g.pop("scores")
            g["average"] = round(sum(sc) / len(sc), 1)
            out.append(g)
        return Response(out)


class InvoicesView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        return Response([invoice_out(i) for i in Invoice.objects.filter(student=st).select_related("term").prefetch_related("lines").order_by("-issued_on")])


class PaymentOptionsView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        c = pay_service.get_settings()
        from payments.service import METHODS
        return Response({"enabled": c.mode != "OFF", "testMode": c.mode == "TEST",
                         "methods": [{"id": m, "label": METHODS[m][0]} for m in pay_service.enabled_methods(c)],
                         "minPayment": float(c.min_payment), "allowPartial": c.allow_partial})


def _own_invoice(request, pk):
    st = me_student(request)
    inv = Invoice.objects.filter(id=pk, student=st).select_related("term").first()
    if inv is None:
        raise NotFound()
    return inv


class PayView(APIView):
    """A student pays their own fees online, from their own account."""
    permission_classes = [only(*STUDENT)]

    def post(self, request, pk):
        inv = _own_invoice(request, pk)
        d = request.data
        try:
            a = pay_service.initiate(request.user, inv, d.get("amount"), str(d.get("method") or ""), str(d.get("phone") or ""), str(d.get("email") or ""))
        except pay_service.PendingExists as e:
            return Response({"detail": "A payment for this invoice is already waiting. Approve it on your phone, or wait for it to time out.",
                             "attemptId": str(e.attempt.id)}, status=409)
        return Response({"attemptId": str(a.id), "status": a.status, "message": a.message if hasattr(a, "message") else ""}, status=201)


class PaymentStatusView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request, pk):
        me_student(request)
        a = PaymentAttempt.objects.select_related("invoice__student").filter(id=pk).first()
        if a is None or str(a.invoice.student.user_id) != str(request.user.id):
            raise NotFound()
        try:
            pay_service.refresh(a.id)
            a.refresh_from_db()
        except Exception:
            pass
        return Response({"status": a.status, "amount": float(a.amount), "method": a.method, "message": a.message if hasattr(a, "message") else ""})


class AttendanceView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        marks = SessionMark.objects.filter(student=st).select_related("session", "session__subject").order_by("-session__date")
        return Response({"registerRate": att.attendance_rate(st, kind="REGISTER"), "lessonRate": att.attendance_rate(st, kind="SUBJECT"),
                         "counts": {s: marks.filter(status=s).count() for s in ("PRESENT", "ABSENT", "LATE", "EXCUSED")},
                         "recent": [{"date": m.session.date, "where": m.session.subject.name if m.session.subject_id else "Register", "status": m.status}
                                    for m in marks[:40]]})


class ConductView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        qs = Offence.objects.filter(student=st).select_related("offence_type", "school_class").order_by("-occurred_on")
        return Response({"active": qs.filter(voided_at__isnull=True).count(),
                         "records": [{"date": o.occurred_on, "type": o.offence_type.name, "severity": o.offence_type.severity,
                                      "description": o.description, "actionTaken": o.action_taken, "voided": o.voided_at is not None} for o in qs]})


class LibraryView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        loans = Loan.objects.filter(borrower_student=st).select_related("book", "borrower_student").order_by("-issued_on")
        return Response({"out": [loan_dict(l) for l in loans if l.returned_on is None],
                         "history": [loan_dict(l) for l in loans if l.returned_on is not None][:30],
                         "fines": float(sum((l.fine_amount for l in loans if l.fine_status != "NONE"), Decimal("0")))})


class LearningView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        courses = Course.objects.filter(school_class_id=st.school_class_id, published=True).select_related("subject", "teacher") if st.school_class_id else []
        out = []
        for c in courses:
            p = lms_service.progress(c, st)
            out.append({"course": c.name, "subject": c.subject.name, "teacher": c.teacher.full_name if c.teacher_id else None,
                        "lessonsDone": p["lessonsDone"], "lessonsTotal": p["lessonsTotal"], "quizzes": p["quizzes"],
                        "quizAverage": p["quizAverage"], "status": p["status"]})
        return Response(out)


class AnnouncementsView(APIView):
    permission_classes = [only(*STUDENT)]

    def get(self, request):
        st = me_student(request)
        qs = Announcement.objects.filter(
            Q(audience__in=["EVERYONE", "ALL_STUDENTS"]) | Q(audience="CLASS", school_class_id=st.school_class_id)).select_related("author").order_by("-created_at")[:50]
        return Response([{"id": str(a.id), "title": a.title, "body": a.body, "from": a.author.full_name if a.author_id else "School",
                          "at": a.created_at} for a in qs])

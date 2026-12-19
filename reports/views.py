import re

from django.db.models import Avg
from django.http import HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import GradeScale, SubjectResult
from academics.views import build_matrix
from accounts.models import SchoolSettings, User
from accounts.permissions import only
from portal.views import children_of
from students.models import SchoolClass, Student, Term
from tenancy.context import get_current_tenant_id
from tenancy.models import Tenant
from tenancy.viewsets import get_param, parse_uuid

from .pdf import build_pdf


def school_info():
    t = Tenant.objects.get(id=get_current_tenant_id())
    s = SchoolSettings.objects.first()
    scale = list(GradeScale.objects.order_by("-min_score").values_list("grade", "min_score", "remark"))
    return {"name": t.name, "address": s.address if s else "", "phone": s.contact_phone if s else "", "scale": scale}


def _grader():
    scale = list(GradeScale.objects.order_by("-min_score"))

    def f(score):
        for g in scale:
            if score >= g.min_score:
                return g.grade, g.remark
        return None, ""
    return f


def build_card(student, term):
    """Everything for one student's report card, from APPROVED results only. None if there are none."""
    rows = list(SubjectResult.objects.filter(student=student, term=term, status="APPROVED")
                .select_related("subject", "school_class__class_teacher", "term__academic_year").order_by("subject__name"))
    if not rows:
        return None
    cls = rows[0].school_class
    grade = _grader()
    avgs = {a["student_id"]: round(float(a["avg"]), 1) for a in
            SubjectResult.objects.filter(term=term, school_class=cls, status="APPROVED").values("student_id").annotate(avg=Avg("score"))}
    mine = avgs[student.id]
    head = User.objects.filter(role="HEADMASTER", is_enabled=True).order_by("created_at").first()
    return {
        "student_id": str(student.id), "student_name": f"{student.first_name} {student.last_name}", "admission_no": student.admission_no,
        "class_name": cls.name, "term_name": term.name, "year_name": term.academic_year.name,
        "rows": [{"subject": r.subject.name, "score": float(r.score), "grade": grade(r.score)[0], "remark": grade(r.score)[1], "comment": r.comment} for r in rows],
        "average": mine, "overall_grade": grade(__import__("decimal").Decimal(str(mine)))[0],
        "position": 1 + sum(1 for v in avgs.values() if v > mine), "class_size": len(avgs),
        "class_teacher": cls.class_teacher.full_name if cls.class_teacher_id else "", "class_teacher_id": cls.class_teacher_id,
        "headmaster": head.full_name if head else "",
    }


def pdf_response(cards, filename):
    resp = HttpResponse(build_pdf(cards, school_info()), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{re.sub(r"[^A-Za-z0-9._-]+", "_", filename)}"'
    return resp


def get_term(request):
    t = Term.objects.select_related("academic_year").filter(id=parse_uuid(get_param(request, "term_id"), "termId")).first()
    if t is None:
        raise NotFound("Term not found.")
    return t


def require_class_teacher(user, school_class):
    if user.role == "TEACHER" and str(school_class.class_teacher_id) != str(user.id):
        raise PermissionDenied("Only the class teacher of this class can print its report cards.")


class StudentReportView(APIView):
    """One report card. Staff: admin, headmaster, or the class teacher. Parents: their own child only."""
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER", "PARENT")]

    def get(self, request, pk):
        term = get_term(request)
        student = Student.objects.filter(id=pk).first()
        if student is None or (request.user.role == "PARENT" and not children_of(request.user.id).filter(id=pk).exists()):
            raise NotFound()
        card = build_card(student, term)
        if card is None:
            raise NotFound("There are no approved results for this student in this term.")
        if request.user.role == "TEACHER" and str(card["class_teacher_id"]) != str(request.user.id):
            raise PermissionDenied("Only the class teacher of this class can print its report cards.")
        return pdf_response([card], f"report-card-{student.admission_no}-{term.name}.pdf")


class ClassReportView(APIView):
    """Every report card of a class in one PDF, one page per student, ready to print."""
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        term = get_term(request)
        cls = SchoolClass.objects.filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        if cls is None:
            raise NotFound("Class not found.")
        require_class_teacher(request.user, cls)
        cards = [c for c in (build_card(s, term) for s in Student.objects.filter(school_class=cls).order_by("last_name", "first_name")) if c]
        if not cards:
            raise NotFound("There are no approved results for this class in this term yet.")
        return pdf_response(cards, f"report-cards-{cls.name}-{term.name}.pdf")


class ReportListView(APIView):
    """Feeds the Report cards screen: which students of a class have approved results."""
    permission_classes = [only("ADMIN", "HEADMASTER", "TEACHER")]

    def get(self, request):
        term = get_term(request)
        cls = SchoolClass.objects.select_related("class_teacher").filter(id=parse_uuid(get_param(request, "class_id"), "classId")).first()
        if cls is None:
            raise NotFound("Class not found.")
        require_class_teacher(request.user, cls)
        have = set(SubjectResult.objects.filter(term=term, school_class=cls, status="APPROVED").values_list("student_id", flat=True))
        studs = Student.objects.filter(school_class=cls, status="ACTIVE").order_by("last_name", "first_name")
        return Response({"class_name": cls.name, "term_name": term.name, "status": build_matrix(cls, term, request.user)["status"],
                         "students": [{"id": str(s.id), "name": f"{s.first_name} {s.last_name}", "admission_no": s.admission_no,
                                       "has_results": s.id in have} for s in studs]})

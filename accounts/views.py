import secrets

from django.contrib.auth.hashers import make_password
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.models import ClassSubjectTeacher, GradeScale, Subject
from academics.services import class_status, term_snapshot
from fees.models import FeeItem, Invoice
from fees.services import annotate_paid, finance_summary
from students.models import AcademicYear, GradeLevel, SchoolClass, Student, StudentGuardian, Term
from tenancy.context import get_current_tenant_id
from tenancy.models import Tenant
from tenancy.tokens import issue_token
from tenancy.viewsets import Conflict, TenantModelViewSet

from .models import SchoolSettings, User
from .permissions import only
from .serializers import UserSerializer
from .throttles import LoginThrottle


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        if get_current_tenant_id() is None:
            return Response({"error": "School code is required"}, status=400)
        email = str(request.data.get("email", "")).strip()
        password = str(request.data.get("password", ""))
        user = User.objects.filter(email__iexact=email, is_enabled=True).first()
        if user is None or not user.check_password(password):
            return Response({"error": "Invalid email or password"}, status=401)
        return Response({"token": issue_token(user), "fullName": user.full_name, "role": user.role,
                         "mustChangePassword": user.must_change_password})


class UserViewSet(TenantModelViewSet):
    model = User
    serializer_class = UserSerializer
    permission_classes = [only("ADMIN")]
    search_fields = ("full_name", "email")
    ordering = ("full_name",)

    def base_queryset(self):
        qs = User.objects.all()
        role = self.request.query_params.get("role")
        return qs.filter(role=role) if role else qs

    def perform_update(self, serializer):
        if str(serializer.instance.id) == str(self.request.user.id):
            d = serializer.validated_data
            if ("role" in d and d["role"] != serializer.instance.role) or d.get("is_enabled") is False:
                raise ValidationError({"detail": "You cannot change your own role or disable your own account."})
        super().perform_update(serializer)

    def check_delete(self, instance):
        if str(instance.id) == str(self.request.user.id):
            raise Conflict("You cannot delete your own account.")

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        if str(user.id) == str(request.user.id):
            raise Conflict("Use \"Change password\" to change your own password.")
        temp = make_temporary_password()
        user.password = make_password(temp)
        user.must_change_password = True
        user.save()
        return Response({"temporary_password": temp})


_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no look-alike characters


def make_temporary_password(n=10):
    return "".join(secrets.choice(_ALPHABET) for _ in range(n))


def current_term():
    return Term.objects.filter(is_current=True).first() or Term.objects.order_by("-start_date").first()


class MeView(APIView):
    def get(self, request):
        uid = request.user.id
        tenant = Tenant.objects.filter(id=request.user.tenant_id).first()
        led = SchoolClass.objects.filter(class_teacher_id=uid).order_by("name")
        teaching = ClassSubjectTeacher.objects.filter(teacher_id=uid).select_related("school_class", "subject") \
            .order_by("school_class__name", "subject__name")
        return Response({
            "id": uid, "full_name": request.user.full_name, "role": request.user.role,
            "must_change_password": User.objects.filter(id=uid, must_change_password=True).exists(),
            "school_name": tenant.name if tenant else "", "currency": tenant.currency if tenant else "ZMW",
            "site_slug": tenant.slug if tenant else "",
            "school_logo": __import__("schoolsetup.models", fromlist=["school_logo_url"]).school_logo_url(tenant) if tenant else "",
            "class_teacher_of": [{"id": str(c.id), "name": c.name} for c in led],
            "teaching": [{"class_id": str(a.school_class_id), "class_name": a.school_class.name,
                          "subject_id": str(a.subject_id), "subject_name": a.subject.name} for a in teaching],
        })


class DashboardView(APIView):
    def get(self, request):
        u = request.user
        term = current_term()
        out = {"role": u.role, "term": {"id": str(term.id), "name": term.name} if term else None,
               "stats": [], "setup": [], "tasks": [], "warnings": []}
        snap = term_snapshot(term.id) if term and u.role in ("ADMIN", "HEADMASTER", "TEACHER") else {}

        if u.role in ("ADMIN", "HEADMASTER", "FINANCE"):
            out["stats"] += [
                {"label": "Active students", "value": Student.objects.filter(status="ACTIVE").count(), "kind": "number"},
                {"label": "Classes", "value": SchoolClass.objects.count(), "kind": "number"},
            ]
        if u.role == "ADMIN":
            out["stats"].append({"label": "Staff accounts", "value": User.objects.filter(role__in=["TEACHER", "HEADMASTER", "FINANCE"]).count(), "kind": "number"})
            out["setup"] = [
                {"label": "Academic year", "count": AcademicYear.objects.count(), "to": "/years"},
                {"label": "Terms", "count": Term.objects.count(), "to": "/terms"},
                {"label": "Grade levels", "count": GradeLevel.objects.count(), "to": "/grades"},
                {"label": "Classes", "count": SchoolClass.objects.count(), "to": "/classes"},
                {"label": "Subjects", "count": Subject.objects.count(), "to": "/subjects"},
                {"label": "Grading scale", "count": GradeScale.objects.count(), "to": "/grading"},
                {"label": "Staff accounts", "count": User.objects.exclude(role__in=["ADMIN", "PARENT"]).count(), "to": "/users"},
                {"label": "Subject teachers assigned", "count": ClassSubjectTeacher.objects.count(), "to": "/allocations"},
                {"label": "Students", "count": Student.objects.count(), "to": "/students"},
                {"label": "Fee items", "count": FeeItem.objects.count(), "to": "/fee-items"},
            ]
            n = SchoolClass.objects.filter(class_teacher__isnull=True).count()
            if n:
                out["warnings"].append({"text": f"{n} class(es) have no class teacher.", "to": "/classes"})
            n = Student.objects.filter(status="ACTIVE", school_class__isnull=True).count()
            if n:
                out["warnings"].append({"text": f"{n} active student(s) are not in a class.", "to": "/students"})
            if term is None:
                out["warnings"].append({"text": "No term exists yet. Add an academic year and its terms.", "to": "/terms"})
            elif not term.is_current:
                out["warnings"].append({"text": "No term is marked as current.", "to": "/terms"})

        if u.role == "HEADMASTER" and term:
            ready = [c for c in SchoolClass.objects.order_by("name") if class_status(snap.get(c.id, {})) == "COMPILED"]
            approved = [c for c in SchoolClass.objects.all() if class_status(snap.get(c.id, {})) == "APPROVED"]
            out["stats"] += [{"label": "Classes awaiting your approval", "value": len(ready), "kind": "number"},
                             {"label": "Classes approved", "value": len(approved), "kind": "number"}]
            out["tasks"] = [{"label": f"Review and approve results: {c.name}", "status": "COMPILED",
                             "to": f"/results/review/{c.id}/{term.id}"} for c in ready]

        if u.role == "TEACHER" and term:
            for a in ClassSubjectTeacher.objects.filter(teacher_id=u.id).select_related("school_class", "subject") \
                    .order_by("school_class__name", "subject__name"):
                st = snap.get(a.school_class_id, {}).get(a.subject_id, "NOT_STARTED")
                out["tasks"].append({"label": f"Enter results: {a.subject.name} - {a.school_class.name}", "status": st,
                                     "to": f"/results/enter?classId={a.school_class_id}&subjectId={a.subject_id}&termId={term.id}"})
            for c in SchoolClass.objects.filter(class_teacher_id=u.id).order_by("name"):
                out["tasks"].append({"label": f"Compile class results: {c.name}", "status": class_status(snap.get(c.id, {})),
                                     "to": f"/results/compile?classId={c.id}&termId={term.id}"})
            out["stats"] += [{"label": "My subjects", "value": ClassSubjectTeacher.objects.filter(teacher_id=u.id).count(), "kind": "number"},
                             {"label": "Classes I lead", "value": SchoolClass.objects.filter(class_teacher_id=u.id).count(), "kind": "number"}]

        if u.role in ("ADMIN", "HEADMASTER", "FINANCE") and term:
            fs = finance_summary(term)
            out["stats"] += [{"label": f"Billed ({term.name})", "value": fs["billed"], "kind": "money"},
                             {"label": "Collected", "value": fs["collected"], "kind": "money"},
                             {"label": "Outstanding", "value": fs["outstanding"], "kind": "money"}]

        if u.role == "PARENT":
            ids = list(StudentGuardian.objects.filter(guardian__user_id=u.id).values_list("student_id", flat=True))
            total = sum((i.total - i.paid for i in annotate_paid(Invoice.objects.filter(student_id__in=ids))), 0)
            out["stats"] += [{"label": "My children", "value": len(ids), "kind": "number"},
                             {"label": "Fees outstanding", "value": float(total), "kind": "money"}]
        return Response(out)


class SettingsView(APIView):
    def _row(self):
        return SchoolSettings.objects.first() or SchoolSettings.objects.create()

    def _data(self, request):
        r = self._row()
        t = Tenant.objects.filter(id=request.user.tenant_id).first()
        return {"school_name": t.name if t else "", "currency": t.currency if t else "ZMW",
                "payment_instructions": r.payment_instructions, "contact_phone": r.contact_phone, "address": r.address}

    def get(self, request):
        return Response(self._data(request))

    def put(self, request):
        if request.user.role != "ADMIN":
            raise PermissionDenied("Only the school admin can change settings.")
        r = self._row()
        for f in ("payment_instructions", "contact_phone", "address"):
            if f in request.data:
                setattr(r, f, str(request.data[f] or ""))
        r.save()
        return Response(self._data(request))

    patch = put


class ChangePasswordView(APIView):
    """Anyone signed in can change their own password. Clears the 'temporary password' flag."""

    def post(self, request):
        user = User.objects.get(id=request.user.id)
        current = str(request.data.get("current_password") or "")
        new = str(request.data.get("new_password") or "")
        if not user.check_password(current):
            raise ValidationError({"current_password": "That is not your current password."})
        if len(new) < 8:
            raise ValidationError({"new_password": "Use at least 8 characters."})
        if new == current:
            raise ValidationError({"new_password": "Choose a password different from the current one."})
        if new.lower() == user.email.lower() or new.isdigit():
            raise ValidationError({"new_password": "That password is too easy to guess."})
        user.password = make_password(new)
        user.must_change_password = False
        user.save()
        return Response({"ok": True})

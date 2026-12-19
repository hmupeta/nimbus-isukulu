import uuid

from django.db import transaction
from django.db.models import Count
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from academics.access import my_class_ids
from accounts.permissions import OFFICE, STAFF, only, role_permission
from tenancy.viewsets import Conflict, TenantModelViewSet, parse_uuid

from . import serializers as s
from .models import AcademicYear, Guardian, GradeLevel, SchoolClass, Student, StudentGuardian, Term

ADMIN_WRITES_STAFF_READ = role_permission(STAFF, {"ADMIN"})
ADMIN_WRITES_OFFICE_READ = role_permission(OFFICE, {"ADMIN"})


class GradeLevelViewSet(TenantModelViewSet):
    model = GradeLevel
    serializer_class = s.GradeLevelSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    ordering = ("sort_order", "name")
    duplicate_message = "That grade level already exists."


class AcademicYearViewSet(TenantModelViewSet):
    model = AcademicYear
    serializer_class = s.AcademicYearSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    ordering = ("-start_date",)
    duplicate_message = "That academic year already exists."


class TermViewSet(TenantModelViewSet):
    model = Term
    serializer_class = s.TermSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    ordering = ("-start_date",)
    duplicate_message = "That term already exists for this academic year."

    def base_queryset(self):
        return Term.objects.select_related("academic_year")


class SchoolClassViewSet(TenantModelViewSet):
    model = SchoolClass
    serializer_class = s.SchoolClassSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    search_fields = ("name",)
    ordering = ("name",)
    duplicate_message = "That class already exists for this academic year."

    def base_queryset(self):
        qs = SchoolClass.objects.select_related("grade_level", "academic_year", "class_teacher") \
            .annotate(student_count=Count("student", distinct=True))
        u = self.request.user
        if u.role == "TEACHER":
            qs = qs.filter(id__in=my_class_ids(u.id))
        return qs

    def check_delete(self, instance):
        if Student.objects.filter(school_class=instance).exists():
            raise Conflict("This class still has students. Move them to another class first.")


class GuardianViewSet(TenantModelViewSet):
    model = Guardian
    serializer_class = s.GuardianSerializer
    permission_classes = [ADMIN_WRITES_OFFICE_READ]
    search_fields = ("first_name", "last_name", "phone", "email")
    ordering = ("last_name", "first_name")

    def base_queryset(self):
        return Guardian.objects.select_related("user")


class StudentGuardianViewSet(TenantModelViewSet):
    model = StudentGuardian
    serializer_class = s.StudentGuardianSerializer
    permission_classes = [ADMIN_WRITES_OFFICE_READ]
    duplicate_message = "That guardian is already linked to this student."

    def base_queryset(self):
        return StudentGuardian.objects.select_related("student", "guardian") \
            .order_by("student__last_name", "student__first_name")


class StudentViewSet(TenantModelViewSet):
    model = Student
    serializer_class = s.StudentSerializer
    permission_classes = [ADMIN_WRITES_STAFF_READ]
    search_fields = ("first_name", "last_name", "admission_no")
    ordering = ("last_name", "first_name")
    duplicate_message = "A student with that admission number already exists."

    def base_queryset(self):
        qs = Student.objects.select_related("school_class")
        u = self.request.user
        if u.role == "TEACHER":
            qs = qs.filter(school_class_id__in=my_class_ids(u.id))
        class_id = self.request.query_params.get("classId")
        if class_id:
            try:
                qs = qs.filter(school_class_id=uuid.UUID(class_id))
            except ValueError:
                raise ValidationError({"classId": "Not a valid id"})
        return qs


class PromotionView(APIView):
    """Year-end: move selected students up to another class, or mark them as graduated.
    Past results and invoices stay exactly as they were."""
    permission_classes = [only("ADMIN")]

    def post(self, request):
        action = request.data.get("action")
        if action not in ("PROMOTE", "GRADUATE"):
            raise ValidationError({"action": "Choose PROMOTE or GRADUATE."})
        from_class = SchoolClass.objects.filter(id=parse_uuid(request.data.get("from_class_id"), "fromClassId")).first()
        if from_class is None:
            raise NotFound("The class you are moving students from was not found.")
        to_class = None
        if action == "PROMOTE":
            to_class = SchoolClass.objects.filter(id=parse_uuid(request.data.get("to_class_id"), "toClassId")).first()
            if to_class is None:
                raise NotFound("The class you are moving students to was not found.")
            if to_class.id == from_class.id:
                raise ValidationError({"toClassId": "Choose a different class to move students into."})
        ids = [parse_uuid(i, "studentIds") for i in (request.data.get("student_ids") or [])]
        if not ids:
            raise ValidationError({"detail": "Select at least one student."})
        studs = list(Student.objects.filter(id__in=ids, school_class=from_class, status="ACTIVE"))
        if len(studs) != len(set(ids)):
            raise ValidationError({"detail": "Some selected students are not active students of the chosen class."})
        with transaction.atomic():
            for s in studs:
                if action == "PROMOTE":
                    s.school_class = to_class
                else:
                    s.status = "GRADUATED"
                s.save()
        return Response({"moved": len(studs), "action": action, "to_class_name": to_class.name if to_class else None})

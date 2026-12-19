import datetime

from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from portal.views import children_of
from students.models import SchoolClass, Student, Term
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Offence, OffenceType

STAFF = ("ADMIN", "HEADMASTER", "TEACHER")


def offence_dict(o):
    return {"id": str(o.id), "studentId": str(o.student_id), "studentName": f"{o.student.first_name} {o.student.last_name}",
            "className": o.school_class.name, "offenceType": o.offence_type.name, "severity": o.offence_type.severity,
            "occurredOn": o.occurred_on, "description": o.description, "actionTaken": o.action_taken,
            "recordedBy": o.recorded_by.full_name if o.recorded_by_id else None, "createdAt": o.created_at,
            "voided": o.voided_at is not None, "voidReason": o.void_reason}


class OffenceTypesView(APIView):
    permission_classes = [only(*STAFF, "FINANCE")]

    def get(self, request):
        service.ensure_offence_types()
        return Response([{"id": str(t.id), "name": t.name, "severity": t.severity, "active": t.active}
                         for t in OffenceType.objects.order_by("name")])

    def post(self, request):
        if request.user.role not in ("ADMIN", "HEADMASTER"):
            raise PermissionDenied("Only the admin or head teacher manages offence types.")
        name = str(request.data.get("name") or "").strip()
        sev = str(request.data.get("severity") or "MINOR")
        if not name or sev not in OffenceType.Severity.values:
            raise ValidationError({"detail": "Give a name and a severity (MINOR, MAJOR or SERIOUS)."})
        t, _ = OffenceType.objects.get_or_create(name=name, defaults={"severity": sev})
        return Response({"id": str(t.id), "name": t.name, "severity": t.severity, "active": t.active}, status=201)


class OffencesView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        qs = Offence.objects.select_related("student", "school_class", "offence_type", "recorded_by")
        if get_param(request, "class_id"):
            qs = qs.filter(school_class_id=parse_uuid(get_param(request, "class_id"), "classId"))
        if get_param(request, "student_id"):
            qs = qs.filter(student_id=parse_uuid(get_param(request, "student_id"), "studentId"))
        if request.user.role == "TEACHER":
            from academics.access import my_class_ids
            qs = qs.filter(school_class_id__in=my_class_ids(request.user.id))
        return Response([offence_dict(o) for o in qs.order_by("-occurred_on", "-created_at")[:300]])

    def post(self, request):
        d = request.data
        st = Student.objects.select_related("school_class").filter(id=parse_uuid(d.get("student_id"), "studentId")).first()
        ot = OffenceType.objects.filter(id=parse_uuid(d.get("offence_type_id"), "offenceTypeId")).first()
        if st is None or ot is None:
            raise NotFound("Student or offence type not found.")
        try:
            day = datetime.date.fromisoformat(str(d.get("occurred_on") or timezone.localdate().isoformat()))
        except ValueError:
            raise ValidationError({"occurredOn": "Use the format YYYY-MM-DD."})
        o = service.record(st, ot, day, str(d.get("description") or ""), str(d.get("action_taken") or ""), request.user)
        return Response(offence_dict(o), status=201)


class VoidOffenceView(APIView):
    """A mistaken record is voided with a reason, and stays on record. It is never deleted."""
    permission_classes = [only("ADMIN", "HEADMASTER")]

    def post(self, request, pk):
        o = Offence.objects.select_related("student", "school_class", "offence_type", "recorded_by").filter(id=pk).first()
        if o is None:
            raise NotFound()
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Give a reason for voiding this record."})
        if o.voided_at:
            raise ValidationError({"detail": "This record is already voided."})
        o.voided_at, o.void_reason = timezone.now(), reason[:200]
        o.save()
        return Response(offence_dict(o))


class ChildOffencesView(APIView):
    """Parents see every offence recorded against their child, straight away."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        qs = Offence.objects.select_related("student", "school_class", "offence_type", "recorded_by").filter(student=child)
        return Response({"name": f"{child.first_name} {child.last_name}",
                         "active": qs.filter(voided_at__isnull=True).count(),
                         "offences": [offence_dict(o) for o in qs.order_by("-occurred_on")]})

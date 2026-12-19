from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accommodation.models import Allocation
from accounts.permissions import only
from portal.views import children_of
from students.models import Student
from tenancy.viewsets import parse_uuid

from . import service
from .models import Entry

CLINICAL = ("ADMIN", "HEADMASTER", "TEACHER")


def summary(e):
    return {"id": str(e.id), "student": f"{e.student.first_name} {e.student.last_name}", "studentId": str(e.student_id),
            "admittedOn": e.admitted_on, "dischargedOn": e.discharged_on, "inBay": e.discharged_on is None}


class EntriesView(APIView):
    permission_classes = [only(*CLINICAL)]

    def get(self, request):
        qs = Entry.objects.select_related("student").order_by("-admitted_on", "-created_at")
        if request.user.role == "TEACHER":
            ids = Allocation.objects.filter(ended=False, bed__room__residence__warden_id=request.user.id).values_list("student_id", flat=True)
            qs = qs.filter(student_id__in=ids)
        return Response([summary(e) for e in qs[:200]])

    def post(self, request):
        st = Student.objects.filter(id=parse_uuid(request.data.get("student_id"), "studentId")).first()
        if st is None:
            raise NotFound()
        e = service.admit(st, request.user)
        return Response(summary(e), status=201)


class EntryDetailView(APIView):
    """The clinical record: the entry and its notes. Only clinical staff who may treat this student see it."""
    permission_classes = [only(*CLINICAL)]

    def get(self, request, pk):
        e = Entry.objects.select_related("student").filter(id=pk).first()
        if e is None:
            raise NotFound()
        if not service.can_treat(request.user, e.student):
            raise PermissionDenied("Clinical records are restricted to the head teacher, the admin and the boarding warden.")
        return Response({**summary(e), "notes": [{"id": str(n.id), "text": n.text, "by": n.written_by.full_name if n.written_by_id else None,
                                                  "at": n.written_at} for n in e.notes.select_related("written_by").order_by("written_at")]})


class NoteView(APIView):
    permission_classes = [only(*CLINICAL)]

    def post(self, request, pk):
        e = Entry.objects.select_related("student").filter(id=pk).first()
        if e is None:
            raise NotFound()
        n = service.add_note(e, request.user, str(request.data.get("text") or ""))
        return Response({"id": str(n.id), "text": n.text, "by": request.user.full_name}, status=201)


class DischargeView(APIView):
    permission_classes = [only(*CLINICAL)]

    def post(self, request, pk):
        e = Entry.objects.select_related("student").filter(id=pk).first()
        if e is None:
            raise NotFound()
        return Response(summary(service.discharge(e, request.user)))


class ChildInfirmaryView(APIView):
    """Parents see that their child was in the sick bay, and when. Never the clinical notes."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        child = children_of(request.user.id).filter(id=pk).first()
        if child is None:
            raise NotFound()
        entries = Entry.objects.filter(student=child).order_by("-admitted_on")
        return Response({"inBay": entries.filter(discharged_on__isnull=True).exists(),
                         "visits": [{"admittedOn": e.admitted_on, "dischargedOn": e.discharged_on} for e in entries]})

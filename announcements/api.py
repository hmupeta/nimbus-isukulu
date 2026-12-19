from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from students.models import SchoolClass
from tenancy.viewsets import parse_uuid

from . import service
from .models import Announcement, AnnouncementRecipient

ANY_STAFF_OR_PARENT = ("ADMIN", "HEADMASTER", "TEACHER", "FINANCE", "PARENT")


def dict_for(a, user_id):
    rec = a.recipients.filter(user_id=user_id).first()
    return {"id": str(a.id), "title": a.title, "body": a.body, "audience": a.audience,
            "className": a.school_class.name if a.school_class_id else None, "authorRole": a.author_role,
            "authorName": a.author.full_name if a.author_id else None, "recipientCount": a.recipient_count,
            "createdAt": a.created_at, "read": bool(rec and rec.read_at), "mine": str(a.author_id) == str(user_id)}


class AudiencesView(APIView):
    """What this person is allowed to send, and to which classes."""
    permission_classes = [only(*ANY_STAFF_OR_PARENT)]

    def get(self, request):
        u = request.user
        classes = []
        if u.role in ("ADMIN", "HEADMASTER"):
            classes = [{"id": str(c.id), "name": c.name} for c in SchoolClass.objects.order_by("name")]
        elif u.role == "TEACHER":
            classes = [{"id": str(c.id), "name": c.name} for c in SchoolClass.objects.filter(class_teacher_id=u.id).order_by("name")]
        labels = {"EVERYONE": "Everyone in the school", "ALL_STAFF": "All staff", "ALL_PARENTS": "All parents",
                  "ALL_STUDENTS": "Parents of all students", "CLASS": "A class (its parents and teachers)", "UNPAID_FEES": "Parents with unpaid fees"}
        return Response({"audiences": [{"id": a, "label": labels[a]} for a in service.allowed_audiences(u)], "classes": classes})


class AnnouncementsView(APIView):
    permission_classes = [only(*ANY_STAFF_OR_PARENT)]

    def get(self, request):
        qs = service.visible_to(request.user)
        return Response([dict_for(a, request.user.id) for a in qs.select_related("author", "school_class")[:200]])

    def post(self, request):
        d = request.data
        cls = None
        if d.get("class_id"):
            cls = SchoolClass.objects.filter(id=parse_uuid(d["class_id"], "classId")).first()
            if cls is None:
                raise NotFound("Class not found.")
        a = service.send(request.user, str(d.get("title") or ""), str(d.get("body") or ""), str(d.get("audience") or ""), cls)
        return Response(dict_for(a, request.user.id), status=201)


class ReadAnnouncementView(APIView):
    permission_classes = [only(*ANY_STAFF_OR_PARENT)]

    def post(self, request, pk):
        from django.utils import timezone
        rec = AnnouncementRecipient.objects.filter(announcement_id=pk, user_id=request.user.id).first()
        if rec is None:
            raise NotFound()
        if rec.read_at is None:
            rec.read_at = timezone.now()
            rec.save()
        return Response({"read": True})

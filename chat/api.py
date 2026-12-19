from django.db.models import Q
from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import only
from tenancy.viewsets import parse_uuid

from . import service
from .models import Conversation, Member, Message

ANY = ("ADMIN", "HEADMASTER", "TEACHER", "FINANCE", "PARENT")


def person(u):
    return {"id": str(u.id), "name": u.full_name, "role": u.role}


def msg_dict(m, members_read_at):
    return {"id": str(m.id), "senderId": str(m.sender_id), "senderName": m.sender.full_name, "body": m.body,
            "createdAt": m.created_at, "mine": False,
            "file": {"name": m.file_name, "size": m.file_size, "type": m.file_type, "url": f"/api/chat/messages/{m.id}/file"} if m.file else None}


def conv_dict(c, user):
    members = list(c.members.select_related("user"))
    others = [x.user for x in members if x.user_id != user.id]
    if c.kind == "DIRECT":
        title = others[0].full_name if others else "Chat"
    else:
        title = c.title
    last = c.messages.order_by("-created_at").first()
    return {"id": str(c.id), "kind": c.kind, "title": title, "unread": service.unread_for(c, user),
            "lastMessageAt": c.last_message_at, "lastPreview": (last.body[:80] if last and last.body else ("📎 " + last.file_name if last and last.file else "")) if last else "",
            "members": [person(x) for x in others], "memberCount": len(members)}


class PeopleView(APIView):
    """Who you may message: other staff, and parents for staff; teachers and the office for parents."""
    permission_classes = [only(*ANY)]

    def get(self, request):
        me = request.user
        qs = User.objects.filter(is_enabled=True).exclude(id=me.id)
        if me.role == "PARENT":
            qs = qs.exclude(role="PARENT")
        return Response([person(u) for u in qs.order_by("full_name")])


class ConversationsView(APIView):
    permission_classes = [only(*ANY)]

    def get(self, request):
        ids = Member.objects.filter(user_id=request.user.id).values_list("conversation_id", flat=True)
        convs = Conversation.objects.filter(id__in=ids).order_by("-last_message_at", "-created_at")
        return Response([conv_dict(c, request.user) for c in convs])

    def post(self, request):
        d = request.data
        if d.get("kind") == "GROUP":
            c = service.open_group(request.user, d.get("title"), [parse_uuid(x, "userId") for x in (d.get("user_ids") or [])])
        else:
            other = User.objects.filter(id=parse_uuid(d.get("user_id"), "userId"), is_enabled=True).first()
            if other is None:
                raise NotFound("That person is not available to chat.")
            c = service.open_direct(request.user, other)
        return Response(conv_dict(c, request.user), status=201)


class MessagesView(APIView):
    permission_classes = [only(*ANY)]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request, pk):
        if not service.is_member(pk, request.user):
            raise NotFound()
        c = Conversation.objects.get(id=pk)
        qs = c.messages.select_related("sender")
        after = request.query_params.get("after")
        if after:
            qs = qs.filter(created_at__gt=after)
        reads = {str(m.user_id): m.last_read_at for m in c.members.all()}
        out = []
        for m in qs.order_by("created_at")[:200]:
            d = msg_dict(m, reads)
            d["mine"] = str(m.sender_id) == str(request.user.id)
            d["receipt"] = service.receipt(m, reads) if d["mine"] else None
            out.append(d)
        return Response(out)

    def post(self, request, pk):
        if not service.is_member(pk, request.user):
            raise NotFound()
        c = Conversation.objects.get(id=pk)
        m = service.send(c, request.user, request.data.get("body") or "", request.FILES.get("file"))
        d = msg_dict(m, {})
        d.update({"mine": True, "receipt": "SENT"})
        return Response(d, status=201)


class ReadView(APIView):
    permission_classes = [only(*ANY)]

    def post(self, request, pk):
        mem = Member.objects.filter(conversation_id=pk, user_id=request.user.id).first()
        if mem is None:
            raise NotFound()
        mem.last_read_at = timezone.now()
        mem.save()
        return Response({"read": True})


class FileView(APIView):
    """Downloads only to members of the conversation the file was sent in, and only inside the school."""
    permission_classes = [only(*ANY)]

    def get(self, request, pk):
        m = Message.objects.select_related("conversation").filter(id=pk).first()
        if m is None or not m.file or not service.is_member(m.conversation_id, request.user):
            raise Http404()
        return FileResponse(m.file.open("rb"), as_attachment=True, filename=m.file_name or "attachment")

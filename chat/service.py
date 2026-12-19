import os

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Conversation, Member, Message

PARENT = "PARENT"
MAX_FILE_BYTES = 10 * 1024 * 1024
ALLOWED_EXT = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".jpg", ".jpeg", ".png", ".gif",
               ".mp3", ".ogg", ".wav", ".mp4", ".zip"}


def can_chat_directly(a, b):
    """Staff talk to staff and to parents. Parents do not talk to each other, so no family is exposed to another."""
    if str(a.id) == str(b.id):
        return False
    if not b.is_enabled:
        return False
    return not (a.role == PARENT and b.role == PARENT)


def is_member(conversation_id, user):
    return Member.objects.filter(conversation_id=conversation_id, user_id=user.id).exists()


def open_direct(user, other):
    if not can_chat_directly(user, other):
        raise PermissionDenied("You cannot start a chat with that person.")
    mine = Member.objects.filter(user_id=user.id, conversation__kind="DIRECT").values_list("conversation_id", flat=True)
    existing = Member.objects.filter(user_id=other.id, conversation_id__in=mine).first()
    if existing:
        return existing.conversation
    with transaction.atomic():
        c = Conversation.objects.create(kind="DIRECT", created_by_id=user.id)
        Member.objects.bulk_create([Member(tenant_id=c.tenant_id, conversation=c, user_id=user.id, last_read_at=timezone.now()),
                                    Member(tenant_id=c.tenant_id, conversation=c, user_id=other.id)])
    return c


def open_group(user, title, user_ids):
    if user.role == PARENT:
        raise PermissionDenied("Group chats are for staff. Parents can chat one-to-one with a teacher or the office.")
    title = (title or "").strip()[:120]
    if not title:
        raise ValidationError({"title": "Give the group a name."})
    from accounts.models import User
    people = list(User.objects.filter(id__in=user_ids, is_enabled=True).exclude(id=user.id))
    if not people:
        raise ValidationError({"members": "Choose at least one other person."})
    if any(p.role == PARENT for p in people):
        raise ValidationError({"members": "Group chats are for staff only."})
    with transaction.atomic():
        c = Conversation.objects.create(kind="GROUP", title=title, created_by_id=user.id)
        Member.objects.bulk_create([Member(tenant_id=c.tenant_id, conversation=c, user_id=uid, last_read_at=timezone.now() if uid == user.id else None)
                                    for uid in [user.id] + [p.id for p in people]])
    return c


def check_file(upload):
    ext = os.path.splitext(upload.name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise ValidationError({"file": "That file type is not allowed. Send documents, images, audio, video or zip files."})
    if upload.size > MAX_FILE_BYTES:
        raise ValidationError({"file": "Files must be 10 MB or smaller."})


def send(conversation, user, body, upload=None):
    body = (body or "").strip()
    if not body and upload is None:
        raise ValidationError({"body": "Write a message or attach a file."})
    if upload is not None:
        check_file(upload)
    with transaction.atomic():
        m = Message(tenant_id=conversation.tenant_id, conversation=conversation, sender_id=user.id, body=body[:4000])
        if upload is not None:
            m.file.save(upload.name, upload, save=False)
            m.file_name, m.file_size, m.file_type = upload.name[:200], upload.size, (upload.content_type or "")[:100]
        m.save()
        Conversation.objects.filter(id=conversation.id).update(last_message_at=m.created_at)
        Member.objects.filter(conversation=conversation, user_id=user.id).update(last_read_at=m.created_at)
    return m


def receipt(message, members_read_at):
    """WhatsApp-style ticks: one tick sent; two blue ticks when every other member has read it."""
    others = [t for uid, t in members_read_at.items() if uid != str(message.sender_id)]
    if not others:
        return "SENT"
    read = sum(1 for t in others if t and t >= message.created_at)
    if read == len(others):
        return "READ"
    return "PARTIAL" if read else "SENT"


def unread_for(conversation, user):
    mem = Member.objects.filter(conversation=conversation, user_id=user.id).first()
    if mem is None:
        return 0
    qs = Message.objects.filter(conversation=conversation).exclude(sender_id=user.id)
    if mem.last_read_at:
        qs = qs.filter(created_at__gt=mem.last_read_at)
    return qs.count()

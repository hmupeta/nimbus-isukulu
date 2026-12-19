import uuid

from django.db import models

from tenancy.models import TenantModel


def attachment_path(instance, filename):
    """Each school's files sit in their own folder, under a random name, never the original name."""
    safe = "".join(ch for ch in filename if ch.isalnum() or ch in "._-")[:120] or "file"
    return f"chat/{instance.tenant_id}/{uuid.uuid4().hex}_{safe}"


class Conversation(TenantModel):
    class Kind(models.TextChoices):
        DIRECT = "DIRECT"
        GROUP = "GROUP"

    kind = models.CharField(max_length=8, choices=Kind.choices)
    title = models.CharField(max_length=120, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    last_message_at = models.DateTimeField(null=True, blank=True)


class Member(TenantModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="chat_memberships")
    last_read_at = models.DateTimeField(null=True, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "conversation", "user"], name="uniq_chat_member")]


class Message(TenantModel):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    body = models.TextField(blank=True)
    file = models.FileField(upload_to=attachment_path, null=True, blank=True)
    file_name = models.CharField(max_length=200, blank=True)
    file_size = models.IntegerField(default=0)
    file_type = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

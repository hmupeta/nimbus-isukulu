from django.db import models

from tenancy.models import TenantModel


class Announcement(TenantModel):
    class Audience(models.TextChoices):
        EVERYONE = "EVERYONE"
        ALL_STAFF = "ALL_STAFF"
        ALL_PARENTS = "ALL_PARENTS"
        ALL_STUDENTS = "ALL_STUDENTS"       # students have no logins, so this reaches their parents
        CLASS = "CLASS"
        UNPAID_FEES = "UNPAID_FEES"

    title = models.CharField(max_length=150)
    body = models.TextField()
    audience = models.CharField(max_length=20, choices=Audience.choices)
    school_class = models.ForeignKey("students.SchoolClass", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    author = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    author_role = models.CharField(max_length=20)
    recipient_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class AnnouncementRecipient(TenantModel):
    """Who the announcement reached, fixed when it was sent."""
    announcement = models.ForeignKey(Announcement, on_delete=models.CASCADE, related_name="recipients")
    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "announcement", "user"], name="uniq_announcement_recipient")]

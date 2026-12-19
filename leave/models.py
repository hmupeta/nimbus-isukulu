from django.db import models

from tenancy.models import TenantModel

DEFAULT_LEAVE_TYPES = [
    ("Annual leave", 21, True, False),
    ("Sick leave", 10, True, True),       # a medical note is expected for longer absences
    ("Maternity leave", 90, True, True),
    ("Paternity leave", 3, True, False),
    ("Compassionate leave", 5, True, False),
    ("Unpaid leave", None, False, False),
]


class LeaveType(TenantModel):
    """Configured by the school admin. Days per year blank means no limit."""
    name = models.CharField(max_length=80)
    days_per_year = models.IntegerField(null=True, blank=True)
    paid = models.BooleanField(default=True)
    needs_document = models.BooleanField(default=False)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_leave_type_name")]


class LeaveRequest(TenantModel):
    class Status(models.TextChoices):
        PENDING = "PENDING"
        APPROVED = "APPROVED"
        REJECTED = "REJECTED"
        CANCELLED = "CANCELLED"

    staff = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="requests")
    start_date = models.DateField()
    end_date = models.DateField()
    days = models.IntegerField()
    reason = models.CharField(max_length=300, blank=True)
    document_note = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

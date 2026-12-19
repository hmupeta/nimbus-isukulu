from django.db import models
from django.db.models import Q

from tenancy.models import TenantModel


class ClassSession(TenantModel):
    """One register (the whole class, marked by the class teacher) or one subject period (marked by the subject teacher)."""

    class Kind(models.TextChoices):
        REGISTER = "REGISTER"
        SUBJECT = "SUBJECT"

    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.PROTECT, related_name="sessions")
    date = models.DateField()
    kind = models.CharField(max_length=10, choices=Kind.choices)
    subject = models.ForeignKey("academics.Subject", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    marked_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "school_class", "date"], condition=Q(kind="REGISTER"), name="uniq_register_per_class_day"),
            models.UniqueConstraint(fields=["tenant", "school_class", "date", "subject"], condition=Q(kind="SUBJECT"), name="uniq_subject_period_per_day"),
        ]


class SessionMark(TenantModel):
    class Status(models.TextChoices):
        PRESENT = "PRESENT"
        ABSENT = "ABSENT"
        LATE = "LATE"
        EXCUSED = "EXCUSED"

    session = models.ForeignKey(ClassSession, on_delete=models.CASCADE, related_name="marks")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices)
    note = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "session", "student"], name="uniq_mark_per_student_session")]


class MarkChange(TenantModel):
    """Every change to a mark is kept: who changed it, from what, to what, and when."""
    mark = models.ForeignKey(SessionMark, on_delete=models.CASCADE, related_name="changes")
    old_status = models.CharField(max_length=10)
    new_status = models.CharField(max_length=10)
    changed_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    changed_at = models.DateTimeField(auto_now_add=True)


class StaffAttendance(TenantModel):
    class Status(models.TextChoices):
        PRESENT = "PRESENT"
        ABSENT = "ABSENT"
        LATE = "LATE"
        ON_LEAVE = "ON_LEAVE"

    user = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices)
    marked_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "user", "date"], name="uniq_staff_attendance_day")]

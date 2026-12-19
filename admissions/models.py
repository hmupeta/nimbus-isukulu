from django.db import models

from tenancy.models import TenantModel


class Application(TenantModel):
    class Status(models.TextChoices):
        APPLIED = "APPLIED"
        SCREENED = "SCREENED"
        OFFERED = "OFFERED"
        ACCEPTED = "ACCEPTED"
        ENROLLED = "ENROLLED"
        DECLINED = "DECLINED"
        REJECTED = "REJECTED"

    application_no = models.CharField(max_length=30)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, blank=True)
    applying_for_class = models.ForeignKey("students.SchoolClass", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    previous_school = models.CharField(max_length=150, blank=True)
    guardian_first_name = models.CharField(max_length=100)
    guardian_last_name = models.CharField(max_length=100)
    guardian_phone = models.CharField(max_length=30, blank=True)
    guardian_email = models.EmailField(blank=True)
    guardian_relationship = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.APPLIED)
    screening_score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    screening_notes = models.TextField(blank=True)
    offer_class = models.ForeignKey("students.SchoolClass", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    offer_deadline = models.DateField(null=True, blank=True)
    enrolled_student = models.ForeignKey("students.Student", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "application_no"], name="uniq_application_no")]


class Stage(TenantModel):
    """Every movement of an application, kept permanently: who did it, when, and why."""
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="stages")
    from_status = models.CharField(max_length=10, blank=True)
    to_status = models.CharField(max_length=10)
    by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=300, blank=True)
    at = models.DateTimeField(auto_now_add=True)

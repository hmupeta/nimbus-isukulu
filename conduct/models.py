from django.db import models

from tenancy.models import TenantModel

DEFAULT_OFFENCES = [("Late coming", "MINOR"), ("Uniform not worn", "MINOR"), ("Missing homework", "MINOR"),
                    ("Disrespect to staff", "MAJOR"), ("Truancy", "MAJOR"), ("Fighting", "SERIOUS"),
                    ("Bullying", "SERIOUS"), ("Phone in class", "MINOR")]


class OffenceType(TenantModel):
    class Severity(models.TextChoices):
        MINOR = "MINOR"
        MAJOR = "MAJOR"
        SERIOUS = "SERIOUS"

    name = models.CharField(max_length=100)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MINOR)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "name"], name="uniq_offence_type_name")]


class Offence(TenantModel):
    """A recorded offence. It is never deleted: a mistake is voided with a reason, and the record stays."""
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="offences")
    offence_type = models.ForeignKey(OffenceType, on_delete=models.PROTECT, related_name="offences")
    school_class = models.ForeignKey("students.SchoolClass", on_delete=models.PROTECT, related_name="+")
    occurred_on = models.DateField()
    description = models.CharField(max_length=500, blank=True)
    action_taken = models.CharField(max_length=300, blank=True)
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)

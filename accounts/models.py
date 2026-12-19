from django.contrib.auth.hashers import check_password, make_password
from django.db import models

from tenancy.models import TenantModel


class User(TenantModel):
    class Role(models.TextChoices):
        ADMIN = "ADMIN"
        HEADMASTER = "HEADMASTER"
        TEACHER = "TEACHER"
        FINANCE = "FINANCE"
        PARENT = "PARENT"
        STUDENT = "STUDENT"

    email = models.EmailField()
    password = models.CharField(max_length=128)
    full_name = models.CharField(max_length=200)
    role = models.CharField(max_length=30, choices=Role.choices)
    is_enabled = models.BooleanField(default=True)
    must_change_password = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "email"], name="uniq_user_email_per_school")]

    def set_password(self, raw):
        self.password = make_password(raw)

    def check_password(self, raw):
        return check_password(raw, self.password)

    def __str__(self):
        return self.email


class SchoolSettings(TenantModel):
    """One row per school: contact details and the instructions parents see for paying fees."""
    payment_instructions = models.TextField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    address = models.CharField(max_length=300, blank=True)

import secrets

from django.db import models

from tenancy.models import TenantModel


def new_verify_token():
    return secrets.token_urlsafe(24)


class WhatsAppSettings(TenantModel):
    """One row per school. Secrets are stored encrypted (see tenancy/secrets.py)."""

    class Mode(models.TextChoices):
        OFF = "OFF"    # nothing is queued
        TEST = "TEST"  # messages are recorded and shown, but never sent
        LIVE = "LIVE"  # messages are sent through the WhatsApp Cloud API

    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.OFF)
    phone_number_id = models.CharField(max_length=40, blank=True)
    access_token_enc = models.TextField(blank=True)
    app_secret_enc = models.TextField(blank=True)
    verify_token = models.CharField(max_length=64, default=new_verify_token)
    default_country_code = models.CharField(max_length=5, default="260")
    language = models.CharField(max_length=10, default="en")
    tpl_results = models.CharField(max_length=100, default="results_released")
    tpl_invoice = models.CharField(max_length=100, default="invoice_issued")
    tpl_payment = models.CharField(max_length=100, default="payment_received")
    tpl_reminder = models.CharField(max_length=100, default="fee_reminder")
    send_results = models.BooleanField(default=True)
    send_invoice = models.BooleanField(default=True)
    send_payment = models.BooleanField(default=True)
    send_reminder = models.BooleanField(default=True)


class Notification(TenantModel):
    """The outbox: one row per message. Rows are kept as a record of what parents were told."""

    class Kind(models.TextChoices):
        RESULTS_RELEASED = "RESULTS_RELEASED"
        INVOICE_ISSUED = "INVOICE_ISSUED"
        PAYMENT_RECEIVED = "PAYMENT_RECEIVED"
        FEE_REMINDER = "FEE_REMINDER"
        TEST = "TEST"

    class Status(models.TextChoices):
        QUEUED = "QUEUED"
        SENT = "SENT"
        DELIVERED = "DELIVERED"
        READ = "READ"
        FAILED = "FAILED"
        SKIPPED = "SKIPPED"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    guardian = models.ForeignKey("students.Guardian", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    student = models.ForeignKey("students.Student", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    to_phone = models.CharField(max_length=20, blank=True)
    template_name = models.CharField(max_length=100)
    language = models.CharField(max_length=10)
    params = models.JSONField(default=list)
    preview = models.TextField(blank=True)
    error = models.CharField(max_length=300, blank=True)
    attempts = models.IntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=120, blank=True)
    dedupe_key = models.CharField(max_length=200)  # the same event can never be queued twice
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "dedupe_key"], name="uniq_notification_event")]
        indexes = [models.Index(fields=["tenant", "status"], name="notif_status_idx")]

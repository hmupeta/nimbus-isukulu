from django.db import models

from tenancy.models import TenantModel


class SchoolSubscription(TenantModel):
    """What a school owes the platform. One row per school, created on first use (a 30-day free trial)."""
    trial_ends = models.DateField()
    paid_through = models.DateField(null=True, blank=True)   # set when a term invoice is paid
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant"], name="uniq_subscription_per_school")]


class SubscriptionInvoice(TenantModel):
    """A bill the PLATFORM issues to the school (not a parent's fee invoice)."""

    class Kind(models.TextChoices):
        SETUP = "SETUP"   # one-off onboarding fee
        TERM = "TERM"     # the per-term subscription, priced by pupil band

    class Status(models.TextChoices):
        OPEN = "OPEN"
        PAID = "PAID"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    number = models.CharField(max_length=30)
    label = models.CharField(max_length=80)           # for example "Term 1 2027"
    pupil_count = models.IntegerField(default=0)       # active pupils when the bill was made
    band = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=6, choices=Status.choices, default=Status.OPEN)
    issued_on = models.DateField()
    due_on = models.DateField()
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "number"], name="uniq_subscription_invoice_number")]


class SubscriptionPayment(TenantModel):
    """Money the platform received from a school. Never deleted; a wrong one is corrected by a new record."""

    class Method(models.TextChoices):
        MOMO = "MOMO"
        BANK = "BANK"
        CARD = "CARD"
        CASH = "CASH"
        STRIPE = "STRIPE"
        PAYPAL = "PAYPAL"

    invoice = models.ForeignKey(SubscriptionInvoice, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=6, choices=Method.choices)
    reference = models.CharField(max_length=100)     # the provider or bank reference: must be unique per school
    received_on = models.DateField()
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "reference"], name="uniq_subscription_payment_ref")]


class SubscriptionAttempt(TenantModel):
    """One online payment by a school's admin towards a platform invoice. Money is recorded ONLY when the provider confirms."""

    class Status(models.TextChoices):
        PENDING = "PENDING"
        SUCCEEDED = "SUCCEEDED"
        FAILED = "FAILED"
        EXPIRED = "EXPIRED"

    invoice = models.ForeignKey(SubscriptionInvoice, on_delete=models.PROTECT, related_name="attempts")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="ZMW")
    charge_currency = models.CharField(max_length=3, blank=True)
    charge_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    method = models.CharField(max_length=20)
    msisdn = models.CharField(max_length=20, blank=True)
    gateway = models.CharField(max_length=20)
    reference = models.CharField(max_length=40)
    provider_ref = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    failure_reason = models.CharField(max_length=300, blank=True)
    note = models.CharField(max_length=300, blank=True)
    checkout_url = models.TextField(blank=True)
    payer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    payment = models.ForeignKey(SubscriptionPayment, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    last_checked_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "reference"], name="uniq_subscription_attempt_ref")]

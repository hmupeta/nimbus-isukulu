from django.db import models

from notifications.models import new_verify_token
from tenancy.models import TenantModel


class PaymentSettings(TenantModel):
    """One row per school: how parents may pay online. Secrets are stored encrypted."""

    class Mode(models.TextChoices):
        OFF = "OFF"    # parents see the school's "how to pay" instructions only
        TEST = "TEST"  # a built-in simulator: the whole flow works, no real money moves
        LIVE = "LIVE"  # real payments through the provider

    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.OFF)
    gateway = models.CharField(max_length=20, default="LIPILA")
    lipila_env = models.CharField(max_length=10, default="SANDBOX")  # SANDBOX or LIVE keys
    api_key_enc = models.TextField(blank=True)
    webhook_secret_enc = models.TextField(blank=True)
    webhook_token = models.CharField(max_length=64, default=new_verify_token)
    public_base_url = models.CharField(max_length=200, blank=True)   # https://school.example.com (for provider callbacks)
    # MTN Mobile Money can be connected directly to MTN instead of through the aggregator (Lipila)
    mtn_provider = models.CharField(max_length=12, default="LIPILA")   # LIPILA or MTN_DIRECT
    mtn_env = models.CharField(max_length=12, default="sandbox")       # sandbox, or mtnzambia for real money
    mtn_subscription_key_enc = models.TextField(blank=True)
    mtn_api_user = models.CharField(max_length=40, blank=True)         # a UUID, not a secret
    mtn_api_key_enc = models.TextField(blank=True)
    # Airtel Money can also be connected directly to Airtel (its Open API)
    airtel_provider = models.CharField(max_length=20, default="LIPILA")   # LIPILA or AIRTEL_DIRECT
    airtel_env = models.CharField(max_length=12, default="uat")           # uat (testing) or production
    airtel_client_id = models.CharField(max_length=120, blank=True)
    airtel_client_secret_enc = models.TextField(blank=True)
    # International cards / PayPal. Neither handles kwacha, so the school sets an exchange rate.
    stripe_secret_key_enc = models.TextField(blank=True)
    stripe_webhook_secret_enc = models.TextField(blank=True)
    paypal_env = models.CharField(max_length=10, default="sandbox")       # sandbox or live
    paypal_client_id = models.CharField(max_length=160, blank=True)
    paypal_secret_enc = models.TextField(blank=True)
    intl_currency = models.CharField(max_length=3, default="USD")
    intl_rate = models.DecimalField(max_digits=12, decimal_places=4, default=0)  # kwacha per 1 unit of intl_currency
    enable_stripe = models.BooleanField(default=False)  # off by default: Stripe is not open to Zambian businesses
    enable_paypal = models.BooleanField(default=False)  # off by default: PayPal Zambia accounts cannot receive
    enable_mtn = models.BooleanField(default=True)
    enable_airtel = models.BooleanField(default=True)
    enable_zamtel = models.BooleanField(default=True)
    enable_card = models.BooleanField(default=False)  # off until tested in the provider's sandbox
    min_payment = models.DecimalField(max_digits=10, decimal_places=2, default=5)
    allow_partial = models.BooleanField(default=True)


class PaymentAttempt(TenantModel):
    """One try at paying an invoice online. A fees.Payment is created only when the provider CONFIRMS success."""

    class Status(models.TextChoices):
        PENDING = "PENDING"      # waiting for the parent to approve
        SUCCEEDED = "SUCCEEDED"
        FAILED = "FAILED"
        EXPIRED = "EXPIRED"      # no answer in time (a late success is still recorded)

    invoice = models.ForeignKey("fees.Invoice", on_delete=models.PROTECT, related_name="+")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="ZMW")
    charge_currency = models.CharField(max_length=3, blank=True)   # what the payer is actually charged (Stripe / PayPal)
    charge_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    method = models.CharField(max_length=20)
    msisdn = models.CharField(max_length=20, blank=True)
    gateway = models.CharField(max_length=20)
    reference = models.CharField(max_length=40)           # our id, sent to the provider
    provider_ref = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    failure_reason = models.CharField(max_length=300, blank=True)
    note = models.CharField(max_length=300, blank=True)
    checkout_url = models.TextField(blank=True)
    payer = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    payment = models.OneToOneField("fees.Payment", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    expires_at = models.DateTimeField()
    last_checked_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "reference"], name="uniq_attempt_reference")]
        indexes = [models.Index(fields=["tenant", "status"], name="attempt_status_idx")]

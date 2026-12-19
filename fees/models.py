import datetime

from django.db import models

from tenancy.models import TenantModel


class FeeItem(TenantModel):
    """A charge for a term. grade_level empty = charged to every grade."""
    name = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    term = models.ForeignKey("students.Term", on_delete=models.PROTECT)
    grade_level = models.ForeignKey("students.GradeLevel", null=True, blank=True, on_delete=models.PROTECT)
    income_code = models.CharField(max_length=10, default="4010")   # which income account this fee earns into
    kind = models.CharField(max_length=10, choices=[("MANDATORY", "Mandatory"), ("OPTIONAL", "Optional")], default="MANDATORY")


class Invoice(TenantModel):
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT)
    term = models.ForeignKey("students.Term", on_delete=models.PROTECT)
    number = models.CharField(max_length=30)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    issued_on = models.DateField(default=datetime.date.today)
    due_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="uniq_invoice_number"),
            models.UniqueConstraint(fields=["tenant", "student", "term"], name="uniq_invoice_per_term"),
        ]


class InvoiceLine(TenantModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    account_code = models.CharField(max_length=10, default="4010")
    kind = models.CharField(max_length=10, default="MANDATORY")   # MANDATORY, or OPTIONAL (opted in: swimming, transport, boarding)


class Payment(TenantModel):
    """Money received. Never deleted: a mistake is VOIDED with a reason, so the history stays intact."""

    class Method(models.TextChoices):
        CASH = "CASH"
        BANK_TRANSFER = "BANK_TRANSFER"
        MTN_MOMO = "MTN_MOMO"
        AIRTEL_MONEY = "AIRTEL_MONEY"
        ZAMTEL_MONEY = "ZAMTEL_MONEY"
        CARD = "CARD"
        STRIPE = "STRIPE"
        PAYPAL = "PAYPAL"
        OTHER = "OTHER"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=20, choices=Method.choices)
    reference = models.CharField(max_length=100, blank=True)
    received_on = models.DateField(default=datetime.date.today)
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_void = models.BooleanField(default=False)
    void_reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class FeeOptIn(TenantModel):
    """A student (or parent, for their child) opting in to an optional fee such as swimming or transport."""
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="fee_opt_ins")
    fee_item = models.ForeignKey(FeeItem, on_delete=models.PROTECT, related_name="opt_ins")
    opted_in_at = models.DateTimeField(auto_now_add=True)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "student", "fee_item"], name="uniq_fee_opt_in")]

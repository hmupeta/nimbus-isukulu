from django.db import models
from django.db.models import Q

from tenancy.models import TenantModel


class Account(TenantModel):
    """One line of the school's chart of accounts."""

    class Kind(models.TextChoices):
        ASSET = "ASSET"
        LIABILITY = "LIABILITY"
        EQUITY = "EQUITY"
        INCOME = "INCOME"
        EXPENSE = "EXPENSE"

    code = models.CharField(max_length=10)
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "code"], name="uniq_account_code_per_school")]
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.name}"


class JournalEntry(TenantModel):
    """A posted transaction. Entries are never edited or deleted. A mistake is corrected by a reversing entry."""

    class Source(models.TextChoices):
        INVOICE = "INVOICE"
        PAYMENT = "PAYMENT"
        REVERSAL = "REVERSAL"
        MANUAL = "MANUAL"
        PAYROLL = "PAYROLL"

    number = models.CharField(max_length=30)
    date = models.DateField()
    description = models.CharField(max_length=200)
    source = models.CharField(max_length=10, choices=Source.choices)
    source_key = models.CharField(max_length=80)           # stops the same document being posted twice
    reverses = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversed_by")
    posted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "number"], name="uniq_journal_number"),
            models.UniqueConstraint(fields=["tenant", "source_key"], name="uniq_journal_source_key"),
        ]
        ordering = ["date", "created_at"]


class JournalLine(TenantModel):
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="lines")
    debit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    memo = models.CharField(max_length=200, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(debit__gte=0) & Q(credit__gte=0) & (Q(debit=0) | Q(credit=0)), name="journal_line_one_side"),
        ]


class Budget(TenantModel):
    """A yearly plan for one account. Used for budget-versus-actual reports."""
    account = models.ForeignKey(Account, on_delete=models.PROTECT, related_name="budgets")
    year = models.IntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "account", "year"], name="uniq_budget_per_account_year")]

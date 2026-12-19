from django.db import models

from tenancy.models import TenantModel

# Seeded values. They are NOT verified against ZRA/NAPSA/NHIMA publications. The school admin must confirm them.
DEFAULT_BANDS = [
    {"from": "0", "to": "5100", "rate": "0"},
    {"from": "5100", "to": "7100", "rate": "20"},
    {"from": "7100", "to": "9200", "rate": "30"},
    {"from": "9200", "to": None, "rate": "37"},
]


class StatutoryTable(TenantModel):
    """Editable statutory rates. Create a new row whenever the government changes a rate; old rows stay for past payslips."""
    effective_from = models.DateField()
    paye_bands = models.JSONField(default=list)            # [{"from","to","rate"}] monthly, percent rates
    napsa_employee_rate = models.DecimalField(max_digits=6, decimal_places=3, default=5)    # percent
    napsa_employer_rate = models.DecimalField(max_digits=6, decimal_places=3, default=5)
    napsa_monthly_ceiling = models.DecimalField(max_digits=12, decimal_places=2, default="1708.20")
    nhima_employee_rate = models.DecimalField(max_digits=6, decimal_places=3, default=1)
    nhima_employer_rate = models.DecimalField(max_digits=6, decimal_places=3, default=1)
    napsa_deductible_for_paye = models.BooleanField(default=True)  # confirm with ZRA
    source_note = models.CharField(max_length=300, default="Seeded defaults. Not yet confirmed against ZRA, NAPSA or NHIMA publications.")
    confirmed_by = models.CharField(max_length=120, blank=True)
    confirmed_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from"]
        constraints = [models.UniqueConstraint(fields=["tenant", "effective_from"], name="uniq_statutory_effective_date")]


class StaffMember(TenantModel):
    staff_no = models.CharField(max_length=30)
    full_name = models.CharField(max_length=200)
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2)
    allowances = models.JSONField(default=list)           # [{"name","amount","taxable"}]
    other_deductions = models.JSONField(default=list)     # [{"name","amount"}] e.g. staff loan
    tpin = models.CharField(max_length=30, blank=True)
    napsa_no = models.CharField(max_length=30, blank=True)
    nhima_no = models.CharField(max_length=30, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "staff_no"], name="uniq_staff_no_per_school")]


class PayrollRun(TenantModel):
    """One month's payroll. Once approved, its payslips are frozen; once paid, its cost is posted to the books."""
    class Status(models.TextChoices):
        DRAFT = "DRAFT"
        APPROVED = "APPROVED"
        PAID = "PAID"

    period_year = models.IntegerField()
    period_month = models.IntegerField()
    statutory = models.ForeignKey(StatutoryTable, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    total_net = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_employer_cost = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    created_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    approved_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "period_year", "period_month"], name="uniq_payroll_run_per_month")]


class Payslip(TenantModel):
    run = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name="payslips")
    staff = models.ForeignKey(StaffMember, on_delete=models.PROTECT, related_name="payslips")
    figures = models.JSONField()          # every line on the payslip, frozen when the run was made
    gross = models.DecimalField(max_digits=12, decimal_places=2)
    net = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "run", "staff"], name="uniq_payslip_per_run")]

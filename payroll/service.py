import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounting import services as ledger
from accounting.chart import ensure_chart

from .engine import payslip as compute
from .models import DEFAULT_BANDS, PayrollRun, Payslip, StaffMember, StatutoryTable


def table_for(day):
    """The statutory table in force on a date. Creates the seeded defaults on first use (unconfirmed)."""
    t = StatutoryTable.objects.filter(effective_from__lte=day).first()
    if t is None:
        t = StatutoryTable.objects.create(effective_from=datetime.date(2024, 1, 1), paye_bands=DEFAULT_BANDS)
    return t


def create_run(year, month, user_id):
    if PayrollRun.objects.filter(period_year=year, period_month=month).exists():
        raise ValidationError({"detail": f"A payroll for {month:02d}/{year} already exists."})
    first = datetime.date(year, month, 1)
    table = table_for(first)
    staff = list(StaffMember.objects.filter(active=True).order_by("full_name"))
    if not staff:
        raise ValidationError({"detail": "There are no active staff to pay. Add staff first."})
    with transaction.atomic():
        run = PayrollRun.objects.create(period_year=year, period_month=month, statutory=table, created_by_id=user_id)
        net = cost = Decimal("0")
        for s in staff:
            fig = compute(s, table)
            Payslip.objects.create(run=run, staff=s, figures=fig, gross=Decimal(str(fig["gross"])), net=Decimal(str(fig["net"])))
            net += Decimal(str(fig["net"])); cost += Decimal(str(fig["employerCost"]))
        run.total_net, run.total_employer_cost = net, cost
        run.save()
    return run


def approve(run, user_id):
    if run.status != PayrollRun.Status.DRAFT:
        raise ValidationError({"detail": "Only a draft payroll can be approved."})
    run.status, run.approved_by_id, run.approved_at = PayrollRun.Status.APPROVED, user_id, timezone.now()
    run.save()
    return run


def mark_paid(run):
    """Posts the month's salary cost to the books, balanced: expense on one side, what is owed on the other."""
    if run.status != PayrollRun.Status.APPROVED:
        raise ValidationError({"detail": "Approve the payroll before marking it paid."})
    ensure_chart()
    tot = {k: Decimal("0") for k in ("gross", "net", "paye", "napsa", "nhima", "others", "napsa_er", "nhima_er")}
    for p in run.payslips.all():
        f = p.figures
        tot["gross"] += Decimal(str(f["gross"])); tot["net"] += Decimal(str(f["net"])); tot["paye"] += Decimal(str(f["paye"]))
        tot["napsa"] += Decimal(str(f["napsaEmployee"])); tot["nhima"] += Decimal(str(f["nhimaEmployee"]))
        tot["napsa_er"] += Decimal(str(f["napsaEmployer"])); tot["nhima_er"] += Decimal(str(f["nhimaEmployer"]))
        tot["others"] += sum((Decimal(str(o["amount"])) for o in f["otherDeductions"]), Decimal("0"))
    label = f"Payroll {run.period_month:02d}/{run.period_year}"
    with transaction.atomic():
        ledger.post("PAYROLL", f"PAYROLL:{run.id}", timezone.localdate(), label, [
            ("5000", tot["gross"], 0, "Gross salaries"),
            ("5010", tot["napsa_er"], 0, "Employer NAPSA"),
            ("5020", tot["nhima_er"], 0, "Employer NHIMA"),
            ("2200", 0, tot["net"], "Net pay due to staff"),
            ("2300", 0, tot["paye"], "PAYE to ZRA"),
            ("2310", 0, tot["napsa"] + tot["napsa_er"], "NAPSA to NAPSA"),
            ("2320", 0, tot["nhima"] + tot["nhima_er"], "NHIMA to NHIMA"),
            ("2330", 0, tot["others"], "Other deductions"),
        ])
        run.status, run.paid_at = PayrollRun.Status.PAID, timezone.now()
        run.save()
    return run

"""Payroll calculation. Pure functions: given the statutory table in force, they return every figure on a payslip.
All money is rounded to the ngwee (2 decimal places) at the end of each step, as a payslip would show it."""
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
TWO = Decimal("0.01")


def q(x):
    return Decimal(x).quantize(TWO, rounding=ROUND_HALF_UP)


def paye(taxable, bands):
    """Progressive: each slice of income is taxed only at its own band's rate."""
    tax = ZERO
    for b in bands:
        lo = Decimal(str(b["from"]))
        hi = Decimal(str(b["to"])) if b.get("to") not in (None, "") else None
        rate = Decimal(str(b["rate"])) / 100
        if taxable <= lo:
            continue
        top = taxable if hi is None else min(taxable, hi)
        tax += (top - lo) * rate
    return q(tax)


def payslip(staff, table, period_gross_override=None):
    """Returns every payslip figure. `table` is a StatutoryTable (or any object with the same fields)."""
    earnings = [("Basic salary", Decimal(staff.basic_salary), True)]
    for a in staff.allowances:
        earnings.append((a["name"], Decimal(str(a["amount"])), bool(a.get("taxable", True))))
    gross = q(sum((amt for _, amt, _ in earnings), ZERO))
    taxable_gross = q(sum((amt for _, amt, t in earnings if t), ZERO))
    # NAPSA is on earnings up to the monthly ceiling
    pensionable = min(gross, Decimal(table.napsa_monthly_ceiling))
    napsa_ee = q(pensionable * Decimal(table.napsa_employee_rate) / 100)
    napsa_er = q(pensionable * Decimal(table.napsa_employer_rate) / 100)
    nhima_ee = q(gross * Decimal(table.nhima_employee_rate) / 100)
    nhima_er = q(gross * Decimal(table.nhima_employer_rate) / 100)
    # PAYE on taxable income (NAPSA employee contribution deducted first, if the table says so)
    paye_base = taxable_gross - (napsa_ee if table.napsa_deductible_for_paye else ZERO)
    paye_tax = paye(max(paye_base, ZERO), table.paye_bands)
    others = [(d["name"], q(Decimal(str(d["amount"])))) for d in staff.other_deductions]
    total_deductions = q(napsa_ee + nhima_ee + paye_tax + sum((amt for _, amt in others), ZERO))
    net = q(gross - total_deductions)
    return {
        "earnings": [{"name": n, "amount": float(q(a)), "taxable": t} for n, a, t in earnings],
        "gross": float(gross), "taxableGross": float(taxable_gross), "pensionable": float(pensionable),
        "napsaEmployee": float(napsa_ee), "napsaEmployer": float(napsa_er),
        "nhimaEmployee": float(nhima_ee), "nhimaEmployer": float(nhima_er),
        "payeTaxBase": float(max(paye_base, ZERO)), "paye": float(paye_tax),
        "otherDeductions": [{"name": n, "amount": float(a)} for n, a in others],
        "totalDeductions": float(total_deductions), "net": float(net),
        "employerCost": float(q(gross + napsa_er + nhima_er)),
    }

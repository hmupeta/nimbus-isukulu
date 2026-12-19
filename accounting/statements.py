"""Financial statements built from the ledger. Nothing is typed in: every figure is the sum of posted journal lines."""
import datetime
from decimal import Decimal

from django.db.models import Sum

from fees.models import Invoice
from fees.services import annotate_paid

from .models import Budget, JournalLine

ZERO = Decimal("0")
CASH_CODES = ["1010", "1020", "1030"]
PAYABLE_CODES = ["2200", "2300", "2310", "2320", "2330"]


def _money(x):
    return float(Decimal(x or 0).quantize(Decimal("0.01")))


def _lines(start=None, end=None):
    qs = JournalLine.objects.all()
    if start:
        qs = qs.filter(entry__date__gte=start)
    if end:
        qs = qs.filter(entry__date__lte=end)
    return qs


def _by_account(qs):
    rows = qs.values("account__code", "account__name", "account__kind").annotate(d=Sum("debit"), c=Sum("credit")).order_by("account__code")
    return [{"code": r["account__code"], "name": r["account__name"], "kind": r["account__kind"],
             "debit": r["d"] or ZERO, "credit": r["c"] or ZERO} for r in rows]


def income_statement(start, end):
    accts = _by_account(_lines(start, end))
    revenue = [{"code": a["code"], "name": a["name"], "amount": _money(a["credit"] - a["debit"])} for a in accts if a["kind"] == "INCOME"]
    expenses = [{"code": a["code"], "name": a["name"], "amount": _money(a["debit"] - a["credit"])} for a in accts if a["kind"] == "EXPENSE"]
    tr = sum(x["amount"] for x in revenue)
    te = sum(x["amount"] for x in expenses)
    return {"from": start, "to": end, "revenue": revenue, "totalRevenue": _money(tr), "expenses": expenses,
            "totalExpenses": _money(te), "surplus": _money(tr - te),
            "note": "Surplus or deficit for the period. Not-for-profit schools report this as an income and expenditure statement."}


def _balances_to(day):
    accts = _by_account(_lines(end=day))
    assets = sum((a["debit"] - a["credit"] for a in accts if a["kind"] == "ASSET"), ZERO)
    liab = sum((a["credit"] - a["debit"] for a in accts if a["kind"] == "LIABILITY"), ZERO)
    equity_accts = sum((a["credit"] - a["debit"] for a in accts if a["kind"] == "EQUITY"), ZERO)
    inc = sum((a["credit"] - a["debit"] for a in accts if a["kind"] == "INCOME"), ZERO)
    exp = sum((a["debit"] - a["credit"] for a in accts if a["kind"] == "EXPENSE"), ZERO)
    return accts, assets, liab, equity_accts, inc - exp


def balance_sheet(as_of):
    accts, assets, liab, equity_accts, surplus = _balances_to(as_of)
    def section(kind, sign):
        return [{"code": a["code"], "name": a["name"], "amount": _money(sign(a))} for a in accts if a["kind"] == kind and sign(a) != 0]
    eq_total = equity_accts + surplus
    return {"asOf": as_of,
            "assets": section("ASSET", lambda a: a["debit"] - a["credit"]), "totalAssets": _money(assets),
            "liabilities": section("LIABILITY", lambda a: a["credit"] - a["debit"]), "totalLiabilities": _money(liab),
            "equity": section("EQUITY", lambda a: a["credit"] - a["debit"]) + [{"code": "—", "name": "Surplus to date (income less expenses)", "amount": _money(surplus)}],
            "totalEquity": _money(eq_total), "balanced": abs(assets - (liab + eq_total)) < Decimal("0.005"),
            "difference": _money(assets - (liab + eq_total))}


def cash_flow(start, end):
    cash = JournalLine.objects.filter(account__code__in=CASH_CODES)
    opening = sum((l.debit - l.credit for l in cash.filter(entry__date__lt=start)), ZERO)
    groups = {"Fee receipts": ZERO, "Salaries and statutory payments": ZERO, "Other operating payments and receipts": ZERO, "Reversals of receipts": ZERO}
    for l in cash.filter(entry__date__gte=start, entry__date__lte=end).select_related("entry"):
        amt = l.debit - l.credit
        src = l.entry.source
        if src == "PAYMENT":
            groups["Fee receipts"] += amt
        elif src == "REVERSAL":
            groups["Reversals of receipts"] += amt
        elif src == "PAYROLL":
            groups["Salaries and statutory payments"] += amt
        else:
            groups["Other operating payments and receipts"] += amt
    net = sum(groups.values(), ZERO)
    return {"from": start, "to": end,
            "operating": [{"name": k, "amount": _money(v)} for k, v in groups.items()],
            "netOperating": _money(net), "investing": [], "financing": [],
            "netChange": _money(net), "openingCash": _money(opening), "closingCash": _money(opening + net),
            "note": "Operating activities are grouped by the kind of transaction that moved the cash. No investing or financing "
                    "transactions are recorded yet."}


def equity_changes(start, end):
    _, _, _, eq_open, sur_open = _balances_to(start - datetime.timedelta(days=1))
    _, _, _, eq_close, sur_close = _balances_to(end)
    return {"from": start, "to": end, "opening": _money(eq_open + sur_open), "surplusForPeriod": _money(sur_close - sur_open),
            "otherMovements": _money(eq_close - eq_open), "closing": _money(eq_close + sur_close),
            "note": "No distributions to owners are recorded."}


def receivables_aging(as_of):
    buckets = {"Current (0-30 days)": ZERO, "31-60 days": ZERO, "61-90 days": ZERO, "Over 90 days": ZERO}
    per_student = {}
    for inv in annotate_paid(Invoice.objects.filter(issued_on__lte=as_of).select_related("student")):
        owed = inv.total - inv.paid
        if owed <= 0:
            continue
        days = (as_of - inv.issued_on).days
        key = "Current (0-30 days)" if days <= 30 else "31-60 days" if days <= 60 else "61-90 days" if days <= 90 else "Over 90 days"
        buckets[key] += owed
        name = f"{inv.student.first_name} {inv.student.last_name}"
        per_student[name] = per_student.get(name, ZERO) + owed
    return {"asOf": as_of, "buckets": [{"name": k, "amount": _money(v)} for k, v in buckets.items()],
            "total": _money(sum(buckets.values(), ZERO)),
            "students": [{"name": k, "owed": _money(v)} for k, v in sorted(per_student.items(), key=lambda x: -x[1])]}


def payables_aging(as_of):
    rows = []
    for a in _by_account(_lines(end=as_of)):
        if a["code"] in PAYABLE_CODES and a["credit"] - a["debit"] != 0:
            rows.append({"code": a["code"], "name": a["name"], "amount": _money(a["credit"] - a["debit"])})
    return {"asOf": as_of, "items": rows, "total": _money(sum((Decimal(str(r["amount"])) for r in rows), ZERO)),
            "note": "Amounts owed to staff, ZRA, NAPSA and NHIMA. Payroll obligations clear when a payroll run is marked paid."}


def tax_summary(start, end):
    rows = []
    for code, label in [("2300", "PAYE"), ("2310", "NAPSA (employee and employer)"), ("2320", "NHIMA (employee and employer)")]:
        period = _lines(start, end).filter(account__code=code).aggregate(d=Sum("debit"), c=Sum("credit"))
        before = _lines(end=start - datetime.timedelta(days=1)).filter(account__code=code).aggregate(d=Sum("debit"), c=Sum("credit"))
        opening = (before["c"] or ZERO) - (before["d"] or ZERO)
        accrued = period["c"] or ZERO
        remitted = period["d"] or ZERO
        rows.append({"name": label, "openingOwed": _money(opening), "accrued": _money(accrued), "remitted": _money(remitted),
                     "closingOwed": _money(opening + accrued - remitted)})
    gross = _lines(start, end).filter(account__code="5000").aggregate(d=Sum("debit"))["d"] or ZERO
    return {"from": start, "to": end, "grossPay": _money(gross), "items": rows,
            "note": "Payroll taxes only: PAYE, NAPSA and NHIMA. Accrued is what was deducted or owed in the period; remitted is what was paid over. "
                    "This report does not calculate VAT or income tax on school fees. Confirm the treatment of fee income with ZRA."}


def budget_vs_actual(year, start=None, end=None):
    start = start or datetime.date(year, 1, 1)
    end = end or datetime.date(year, 12, 31)
    actual = {a["code"]: a for a in _by_account(_lines(start, end))}
    rows = []
    for b in Budget.objects.filter(year=year).select_related("account").order_by("account__code"):
        a = actual.get(b.account.code, {"debit": ZERO, "credit": ZERO})
        act = (a["credit"] - a["debit"]) if b.account.kind == "INCOME" else (a["debit"] - a["credit"])
        plan = Decimal(b.amount)
        favourable = act >= plan if b.account.kind == "INCOME" else act <= plan
        rows.append({"code": b.account.code, "name": b.account.name, "kind": b.account.kind, "budget": _money(plan),
                     "actual": _money(act), "variance": _money(act - plan), "favourable": favourable})
    return {"year": year, "from": start, "to": end, "rows": rows}


def cash_runway(as_of):
    cash = JournalLine.objects.filter(account__code__in=CASH_CODES)
    balance = sum((l.debit - l.credit for l in cash.filter(entry__date__lte=as_of)), ZERO)
    since = as_of - datetime.timedelta(days=90)
    flow = sum((l.debit - l.credit for l in cash.filter(entry__date__gt=since, entry__date__lte=as_of)), ZERO)
    monthly = flow / Decimal(3)
    burn = -monthly if monthly < 0 else ZERO
    runway = round(float(balance / burn), 1) if burn > 0 else None
    if balance <= 0 and monthly == 0:
        message = "No cash has been recorded yet, so the runway cannot be estimated."
    elif runway is None:
        message = "Cash is not falling over the last three months, so there is no runway limit at the current rate."
    else:
        message = f"At the current rate, cash lasts about {runway} months."
    return {"asOf": as_of, "cashBalance": _money(balance), "averageMonthlyNetFlow": _money(monthly), "runwayMonths": runway, "message": message}

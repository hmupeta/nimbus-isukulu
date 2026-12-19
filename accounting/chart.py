"""The standard chart every school starts with. Schools can add accounts; the codes below are used by posting rules."""
from .models import Account

DEFAULT_CHART = [
    ("1010", "Cash on hand", "ASSET"),
    ("1020", "Bank current account (ZMW)", "ASSET"),
    ("1030", "Mobile money clearing (MTN, Airtel, Zamtel)", "ASSET"),
    ("1100", "Fees receivable from students", "ASSET"),
    ("2100", "Parent credits (overpayments held)", "LIABILITY"),
    ("3100", "Retained surplus", "EQUITY"),
    ("4010", "Tuition fees income", "INCOME"),
    ("4020", "Levies and other fee income", "INCOME"),
    ("4030", "Accommodation (boarding) fees", "INCOME"),
    ("4090", "Other income", "INCOME"),
    ("5100", "Payment provider charges", "EXPENSE"),
    ("5900", "Fees written off (bad debts)", "EXPENSE"),
    ("5000", "Salaries and wages", "EXPENSE"),
    ("5010", "Employer NAPSA contributions", "EXPENSE"),
    ("5020", "Employer NHIMA contributions", "EXPENSE"),
    ("2200", "Net salaries payable", "LIABILITY"),
    ("2300", "PAYE payable to ZRA", "LIABILITY"),
    ("2310", "NAPSA payable", "LIABILITY"),
    ("2320", "NHIMA payable", "LIABILITY"),
    ("2330", "Other salary deductions payable", "LIABILITY"),
]
CASH, BANK, MOBILE, RECEIVABLE, PARENT_CREDIT, TUITION = "1010", "1020", "1030", "1100", "2100", "4010"
METHOD_ACCOUNT = {"CASH": CASH, "BANK_TRANSFER": BANK, "MTN_MOMO": MOBILE, "AIRTEL_MONEY": MOBILE, "ZAMTEL_MONEY": MOBILE, "CARD": MOBILE, "OTHER": CASH}


def ensure_chart():
    """Creates any missing standard accounts for the school in context. Safe to call many times."""
    for code, name, kind in DEFAULT_CHART:
        Account.objects.get_or_create(code=code, defaults={"name": name, "kind": kind})


def income_codes():
    ensure_chart()
    return set(Account.objects.filter(kind="INCOME", active=True).values_list("code", flat=True))

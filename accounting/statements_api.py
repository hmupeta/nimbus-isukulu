import datetime

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from tenancy.viewsets import get_param

from . import statements as S
from .chart import ensure_chart
from .models import Account, Budget

FIN = ("ADMIN", "FINANCE")


def _d(v, default=None):
    if not v:
        return default
    try:
        return datetime.date.fromisoformat(str(v))
    except ValueError:
        raise ValidationError({"date": "Use the format YYYY-MM-DD."})


class ReportView(APIView):
    permission_classes = [only(*FIN)]

    def get(self, request, name):
        ensure_chart()
        today = datetime.date.today()
        start = _d(get_param(request, "from"), datetime.date(today.year, 1, 1))
        end = _d(get_param(request, "to"), today)
        as_of = _d(get_param(request, "as_of"), today)
        if end < start:
            raise ValidationError({"to": "The end date cannot be before the start date."})
        table = {
            "income": lambda: S.income_statement(start, end),
            "balance-sheet": lambda: S.balance_sheet(as_of),
            "cash-flow": lambda: S.cash_flow(start, end),
            "equity": lambda: S.equity_changes(start, end),
            "receivables-aging": lambda: S.receivables_aging(as_of),
            "payables-aging": lambda: S.payables_aging(as_of),
            "tax": lambda: S.tax_summary(start, end),
            "budget-vs-actual": lambda: S.budget_vs_actual(int(get_param(request, "year") or today.year), start, end),
            "cash-runway": lambda: S.cash_runway(as_of),
        }
        if name not in table:
            raise ValidationError({"report": "Unknown report."})
        return Response(table[name]())


class BudgetView(APIView):
    permission_classes = [only(*FIN)]

    def get(self, request):
        year = int(get_param(request, "year") or datetime.date.today().year)
        return Response([{"accountCode": b.account.code, "account": b.account.name, "year": b.year, "amount": float(b.amount)}
                         for b in Budget.objects.filter(year=year).select_related("account")])

    def put(self, request):
        ensure_chart()
        acct = Account.objects.filter(code=str(request.data.get("account_code") or "")).first()
        if acct is None or acct.kind not in ("INCOME", "EXPENSE"):
            raise ValidationError({"account": "Choose an income or expense account."})
        year = int(request.data.get("year") or datetime.date.today().year)
        try:
            amount = float(request.data.get("amount"))
        except (TypeError, ValueError):
            raise ValidationError({"amount": "Enter the budget as a number."})
        if amount < 0:
            raise ValidationError({"amount": "A budget cannot be negative."})
        Budget.objects.update_or_create(account=acct, year=year, defaults={"amount": amount})
        return Response({"accountCode": acct.code, "year": year, "amount": amount})

import datetime
from decimal import Decimal, InvalidOperation

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only

from django.db.models import Sum

from . import services
from .chart import ensure_chart
from .models import Account, JournalEntry, JournalLine

STAFF = ("ADMIN", "FINANCE")


def entry_dict(e):
    return {"id": str(e.id), "number": e.number, "date": e.date, "description": e.description, "source": e.source,
            "reverses": e.reverses.number if e.reverses_id else None,
            "lines": [{"account": l.account.code, "accountName": l.account.name, "debit": float(l.debit), "credit": float(l.credit), "memo": l.memo}
                      for l in e.lines.select_related("account").order_by("id")]}


class AccountsView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        ensure_chart()
        out = []
        for acc in Account.objects.order_by("code"):
            agg = JournalLine.objects.filter(account=acc).aggregate(d=Sum("debit"), c=Sum("credit"))
            d, c = agg["d"] or 0, agg["c"] or 0
            out.append({"code": acc.code, "name": acc.name, "kind": acc.kind, "active": acc.active, "debit": float(d), "credit": float(c), "balance": float(d - c)})
        return Response(out)


class TrialBalanceView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        tb = services.trial_balance()
        return Response({**tb, "rows": [{**r, "debit": float(r["debit"]), "credit": float(r["credit"]), "balance": float(r["balance"])} for r in tb["rows"]],
                         "totalDebit": float(tb["totalDebit"]), "totalCredit": float(tb["totalCredit"])})


class LedgerView(APIView):
    """Account statement: every movement on one account, with a running balance."""
    permission_classes = [only(*STAFF)]

    def get(self, request, code):
        acc = Account.objects.filter(code=code).first()
        if acc is None:
            raise NotFound("No such account.")
        running, rows = Decimal("0"), []
        for l in JournalLine.objects.filter(account=acc).select_related("entry").order_by("entry__date", "entry__created_at", "id"):
            running += l.debit - l.credit
            rows.append({"date": l.entry.date, "number": l.entry.number, "description": l.entry.description, "memo": l.memo,
                         "debit": float(l.debit), "credit": float(l.credit), "balance": float(running)})
        return Response({"code": acc.code, "name": acc.name, "kind": acc.kind, "rows": rows, "closing": float(running)})


class JournalView(APIView):
    permission_classes = [only(*STAFF)]

    def get(self, request):
        qs = JournalEntry.objects.prefetch_related("lines__account").select_related("reverses")
        if request.query_params.get("source"):
            qs = qs.filter(source=request.query_params["source"])
        if request.query_params.get("from"):
            qs = qs.filter(date__gte=request.query_params["from"])
        if request.query_params.get("to"):
            qs = qs.filter(date__lte=request.query_params["to"])
        return Response([entry_dict(e) for e in qs.order_by("-date", "-created_at")[:300]])

    def post(self, request):
        """A manual journal, for example bank charges. Must balance, or it is not saved."""
        d = request.data
        try:
            date = datetime.date.fromisoformat(str(d.get("date") or ""))
        except ValueError:
            raise ValidationError({"date": "Use the format YYYY-MM-DD."})
        description = str(d.get("description") or "").strip()
        if not description:
            raise ValidationError({"description": "Describe what this entry is for."})
        raw = d.get("lines") or []
        if len(raw) < 2:
            raise ValidationError({"lines": "A journal needs at least two lines."})
        lines = []
        for r in raw:
            code = str(r.get("account") or "")
            if not Account.objects.filter(code=code, active=True).exists():
                raise ValidationError({"lines": f"Account {code or '(blank)'} does not exist in the chart."})
            try:
                dr, cr = Decimal(str(r.get("debit") or 0)), Decimal(str(r.get("credit") or 0))
            except InvalidOperation:
                raise ValidationError({"lines": "Amounts must be numbers."})
            if dr < 0 or cr < 0 or (dr and cr):
                raise ValidationError({"lines": "Each line is either a debit or a credit, never both, and never negative."})
            lines.append((code, dr, cr, str(r.get("memo") or "")))
        try:
            e = services.manual(date, description, lines, request.user.id)
        except services.Unbalanced as err:
            raise ValidationError({"lines": str(err)})
        return Response(entry_dict(e), status=201)


class ReverseView(APIView):
    permission_classes = [only(*STAFF)]

    def post(self, request, pk):
        e = JournalEntry.objects.filter(id=pk).first()
        if e is None:
            raise NotFound()
        if e.source == "REVERSAL":
            raise ValidationError({"detail": "A reversal cannot itself be reversed."})
        key = f"REVERSAL:{e.id}"
        if JournalEntry.objects.filter(source_key=key).exists():
            raise ValidationError({"detail": "This entry has already been reversed."})
        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise ValidationError({"reason": "Give a reason for the reversal."})
        from django.utils import timezone
        lines = [(l.account.code, l.credit, l.debit, f"Reversal: {l.memo}") for l in e.lines.select_related("account")]
        rev = services.post("REVERSAL", key, timezone.localdate(), f"Reversal of {e.number}: {reason}"[:200], lines, user_id=request.user.id, reverses=e)
        return Response(entry_dict(rev), status=201)

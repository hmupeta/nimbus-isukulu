"""Double-entry posting. Every posting checks that debits equal credits before it is saved, and is done once per document."""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from fees.models import Payment

from .chart import BANK, CASH, MOBILE, METHOD_ACCOUNT, PARENT_CREDIT, RECEIVABLE, ensure_chart
from .models import Account, JournalEntry, JournalLine

ZERO = Decimal("0.00")


class Unbalanced(ValueError):
    pass


def _next_number(date):
    seq = JournalEntry.objects.count() + 1
    return f"JE-{date.year}-{seq:05d}"


def _account(code):
    acc = Account.objects.filter(code=code).first()
    if acc is None:
        ensure_chart()
        acc = Account.objects.get(code=code)
    return acc


def post(source, source_key, date, description, lines, user_id=None, reverses=None):
    """lines: [(account_code, debit, credit, memo)]. Saves the entry only when it balances."""
    lines = [(c, Decimal(str(d)), Decimal(str(cr)), m) for c, d, cr, m in lines if Decimal(str(d)) or Decimal(str(cr))]
    dr = sum((d for _, d, _, _ in lines), ZERO)
    cr = sum((c for _, _, c, _ in lines), ZERO)
    if not lines or dr != cr:
        raise Unbalanced(f"Entry '{description}' does not balance: debits {dr} vs credits {cr}.")
    with transaction.atomic():
        ensure_chart()
        entry = JournalEntry.objects.create(number=_next_number(date), date=date, description=description[:200], source=source,
                                            source_key=source_key, reverses=reverses, posted_by_id=user_id)
        # bulk_create skips the model's save(), so the school is set explicitly here (the database checks it too)
        JournalLine.objects.bulk_create([JournalLine(tenant_id=entry.tenant_id, entry=entry, account=_account(c), debit=d, credit=k, memo=(m or "")[:200])
                                         for c, d, k, m in lines])
    return entry


def post_invoice(invoice):
    """Dr Fees receivable / Cr each line's income account. Posted once per invoice."""
    key = f"INVOICE:{invoice.id}"
    if JournalEntry.objects.filter(source_key=key).exists():
        return None
    by_account = {}
    for line in invoice.lines.all():
        by_account[line.account_code] = by_account.get(line.account_code, ZERO) + line.amount
    lines = [(RECEIVABLE, invoice.total, ZERO, f"Invoice {invoice.number}")]
    lines += [(code, ZERO, amt, f"Invoice {invoice.number}") for code, amt in by_account.items()]
    return post("INVOICE", key, invoice.issued_on, f"Invoice {invoice.number} for {invoice.student.first_name} {invoice.student.last_name}", lines)


def post_payment(payment):
    """Dr cash/bank/mobile money for everything received. Cr fees receivable for the part that settled the bill,
    and Cr parent credits for any excess (an overpayment, held until applied)."""
    key = f"PAYMENT:{payment.id}"
    if JournalEntry.objects.filter(source_key=key).exists():
        return None
    inv = payment.invoice
    others = Payment.objects.filter(invoice=inv, is_void=False).exclude(id=payment.id).aggregate(s=Sum("amount"))["s"] or ZERO
    outstanding = max(inv.total - others, ZERO)
    applied = min(payment.amount, outstanding)
    excess = payment.amount - applied
    received_in = METHOD_ACCOUNT.get(payment.method, CASH)
    lines = [(received_in, payment.amount, ZERO, f"{payment.method} {payment.reference or ''}".strip())]
    if applied:
        lines.append((RECEIVABLE, ZERO, applied, f"Applied to {inv.number}"))
    if excess:
        lines.append((PARENT_CREDIT, ZERO, excess, f"Overpayment on {inv.number}"))
    return post("PAYMENT", key, payment.received_on, f"Payment on {inv.number}", lines)


def reverse_payment(payment):
    """A voided payment is undone by a reversing entry. The original entry stays on record."""
    original = JournalEntry.objects.filter(source_key=f"PAYMENT:{payment.id}").first()
    if original is None:
        return None
    key = f"REVERSAL:{original.id}"
    if JournalEntry.objects.filter(source_key=key).exists():
        return None
    lines = [(line.account.code, line.credit, line.debit, f"Reversal: {line.memo}") for line in original.lines.select_related("account")]
    return post("REVERSAL", key, timezone.localdate(), f"Reversal of {original.number}: {payment.void_reason}", lines, reverses=original)


def manual(date, description, lines, user_id):
    return post("MANUAL", f"MANUAL:{timezone.now().isoformat()}:{user_id}", date, description, lines, user_id=user_id)


def trial_balance():
    ensure_chart()
    rows, total_dr, total_cr = [], ZERO, ZERO
    for acc in Account.objects.order_by("code"):
        agg = JournalLine.objects.filter(account=acc).aggregate(d=Sum("debit"), c=Sum("credit"))
        d, c = agg["d"] or ZERO, agg["c"] or ZERO
        total_dr += d; total_cr += c
        rows.append({"code": acc.code, "name": acc.name, "kind": acc.kind, "debit": d, "credit": c, "balance": d - c})
    return {"rows": rows, "totalDebit": total_dr, "totalCredit": total_cr, "balanced": total_dr == total_cr}

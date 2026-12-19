import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from accounting import services as ledger
from accounting.chart import RECEIVABLE, ensure_chart

from .models import FeeOptIn, Invoice, InvoiceLine

ZERO = Decimal("0")


def opted_item_ids(student, term):
    return set(str(x) for x in FeeOptIn.objects.filter(student=student, withdrawn_at__isnull=True, fee_item__term=term).values_list("fee_item_id", flat=True))


def add_optional_line(optin):
    """A student opts in after their invoice was issued: the fee is added to it and posted to the books, once."""
    inv = Invoice.objects.filter(student=optin.student, term=optin.fee_item.term).first()
    if inv is None:
        return None
    item = optin.fee_item
    if InvoiceLine.objects.filter(invoice=inv, kind="OPTIONAL", description=item.name).exists():
        return inv
    with transaction.atomic():
        ensure_chart()
        InvoiceLine.objects.create(invoice=inv, description=item.name, amount=item.amount, account_code=item.income_code, kind="OPTIONAL")
        inv.total = sum((l.amount for l in InvoiceLine.objects.filter(invoice=inv)), ZERO)
        inv.save(update_fields=["total"])
        ledger.post("INVOICE", f"OPTIN:{optin.id}", timezone.localdate(), f"Optional fee {item.name} {inv.number}",
                    [(RECEIVABLE, item.amount, 0, item.name), (item.income_code, 0, item.amount, item.name)])
    return inv


def has_optional_line(optin):
    inv = Invoice.objects.filter(student=optin.student, term=optin.fee_item.term).first()
    return inv is not None and InvoiceLine.objects.filter(invoice=inv, kind="OPTIONAL", description=optin.fee_item.name).exists()

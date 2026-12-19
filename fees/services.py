from decimal import Decimal

from django.db.models import DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce

from .models import Invoice

ZERO = Decimal("0.00")


def annotate_paid(qs):
    return qs.annotate(paid=Coalesce(Sum("payments__amount", filter=Q(payments__is_void=False)), Value(ZERO),
                                     output_field=DecimalField(max_digits=14, decimal_places=2)))


def status_of(total, paid):
    if paid <= 0:
        return "UNPAID"
    return "PAID" if paid >= total else "PARTIAL"


def filter_status(qs, status):
    if status == "UNPAID":
        return qs.filter(paid=0)
    if status == "PAID":
        return qs.filter(paid__gte=F("total"))
    if status == "PARTIAL":
        return qs.filter(paid__gt=0, paid__lt=F("total"))
    return qs


def finance_summary(term):
    invs = list(annotate_paid(Invoice.objects.filter(term=term)))
    billed = sum((i.total for i in invs), ZERO)
    collected = sum((i.paid for i in invs), ZERO)
    counts = {"PAID": 0, "PARTIAL": 0, "UNPAID": 0}
    for i in invs:
        counts[status_of(i.total, i.paid)] += 1
    return {"billed": float(billed), "collected": float(collected), "outstanding": float(billed - collected),
            "invoices": len(invs), "by_status": counts}

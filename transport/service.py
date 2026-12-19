from decimal import Decimal

from rest_framework.exceptions import PermissionDenied, ValidationError

from fees.models import Invoice, InvoiceLine
from fees.services import annotate_paid

from .models import TransportSettings


def settings_for():
    s, _ = TransportSettings.objects.get_or_create(defaults={"unlock_percent": Decimal("50")})
    return s


def gate(student, term):
    """Transport unlocks once the school's share of the transport fee is paid on the student's term invoice.
    NOTE: payments are counted against the whole invoice total, so the transport share is an approximation until a
    transport-only ledger is added."""
    inv = Invoice.objects.filter(student=student, term=term).first()
    if inv is None:
        return {"unlocked": False, "reason": "No fee invoice for this term yet.", "transportFee": 0, "paid": 0, "needed": 0}
    lines = InvoiceLine.objects.filter(invoice=inv, description__icontains="transport")
    fee = sum((l.amount for l in lines), Decimal("0"))
    if fee <= 0:
        return {"unlocked": False, "reason": "There is no transport fee on this term's invoice.", "transportFee": 0, "paid": 0, "needed": 0}
    paid = annotate_paid(Invoice.objects.filter(id=inv.id)).first().paid
    needed = (fee * settings_for().unlock_percent / Decimal("100")).quantize(Decimal("0.01"))
    ok = paid >= needed
    return {"unlocked": ok, "reason": "" if ok else f"Pay at least {needed} of the transport fee to unlock transport.",
            "transportFee": float(fee), "paid": float(paid), "needed": float(needed)}


def can_run(user, route):
    return user.role in ("ADMIN", "HEADMASTER") or (route.driver_id is not None and str(route.driver_id) == str(user.id))


def ensure_can_run(user, route):
    if not can_run(user, route):
        raise PermissionDenied("Only the route's driver, the head teacher or the admin runs this trip.")

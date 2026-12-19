import datetime
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from students.models import Student

from .models import SchoolSubscription, SubscriptionInvoice, SubscriptionPayment

TRIAL_DAYS = 30        # free trial from first use
GRACE_DAYS = 7         # after a term ends unpaid: still works, with a warning
TERM_DAYS = 90         # one paid term extends the school's access by this much
SETUP_FEE = Decimal("2000.00")
# (band name, largest active pupil count in the band, price per term in kwacha). PROPOSED: confirm before launch.
BANDS = [("Starter", 300, Decimal("3500.00")), ("Growth", 800, Decimal("6500.00")), ("Large", None, Decimal("10000.00"))]


def band_for(pupils):
    for name, upto, price in BANDS:
        if upto is None or pupils <= upto:
            return name, price


def get_sub(using="default"):
    sub, _ = SchoolSubscription.objects.using(using).get_or_create(
        defaults={"trial_ends": timezone.localdate() + datetime.timedelta(days=TRIAL_DAYS)})
    return sub


def state(sub, today=None):
    """TRIAL, ACTIVE (paid), GRACE (end passed, still working), or SUSPENDED (writes blocked)."""
    today = today or timezone.localdate()
    end = sub.paid_through or sub.trial_ends
    if today <= end:
        return "ACTIVE" if sub.paid_through else "TRIAL"
    if today <= end + datetime.timedelta(days=GRACE_DAYS):
        return "GRACE"
    return "SUSPENDED"


def blocked_reason():
    """Called by the tenant middleware for every write. Returns a message when the school must not write."""
    if state(get_sub()) == "SUSPENDED":
        return "The school's subscription has expired. Pay the term invoice under Billing to continue. Your records are safe and can still be viewed."
    return None


def issue_invoice(kind, label, using="owner"):
    pupils = Student.objects.using(using).filter(status="ACTIVE").count()
    today = timezone.localdate()
    if kind == "SETUP":
        band, amount = "Setup", SETUP_FEE
    else:
        band, amount = band_for(pupils)
    seq = SubscriptionInvoice.objects.using(using).count() + 1
    return SubscriptionInvoice.objects.using(using).create(
        kind=kind, number=f"SUB-{today.year}-{seq:04d}", label=label, pupil_count=pupils, band=band,
        amount=amount, issued_on=today, due_on=today + datetime.timedelta(days=14))


def record_payment(invoice_number, amount, method, reference, using="owner"):
    """Marks an invoice paid. A TERM payment extends access. Everything happens in one transaction."""
    today = timezone.localdate()
    reference = (reference or "").strip()
    if not reference:
        raise ValueError("A payment needs its reference from the MTN or bank statement. Nothing was recorded.")
    with transaction.atomic(using=using):
        inv = SubscriptionInvoice.objects.using(using).select_for_update().get(number=invoice_number)
        if inv.status == SubscriptionInvoice.Status.PAID:
            raise ValueError(f"{invoice_number} is already paid.")
        if SubscriptionPayment.objects.using(using).filter(reference=reference).exists():
            raise ValueError(f"The reference {reference} has already been recorded: this payment is not added twice.")
        if Decimal(str(amount)).quantize(Decimal("0.01")) != inv.amount:
            raise ValueError(f"The amount must be exactly {inv.amount} for {invoice_number}.")
        SubscriptionPayment.objects.using(using).create(invoice=inv, amount=inv.amount, method=method,
                                                        reference=reference, received_on=today)
        inv.status, inv.paid_at = SubscriptionInvoice.Status.PAID, timezone.now()
        inv.save(using=using)
        sub, _ = SchoolSubscription.objects.using(using).get_or_create(
            defaults={"trial_ends": today + datetime.timedelta(days=TRIAL_DAYS)})
        if inv.kind == SubscriptionInvoice.Kind.TERM:
            start = max(today, sub.paid_through or today)
            sub.paid_through = start + datetime.timedelta(days=TERM_DAYS)
            sub.save(using=using)
    return inv, sub

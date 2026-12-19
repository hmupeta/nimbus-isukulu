import datetime
import logging
import re

from django.db import transaction

from students.models import StudentGuardian
from tenancy.context import get_current_tenant_id
from tenancy.models import Tenant

from .models import Notification, WhatsAppSettings
from .phone import to_whatsapp_number

log = logging.getLogger(__name__)

# The wording the school must register with Meta as approved templates (category UTILITY).
# {{1}}, {{2}} ... are filled from the params in this order.
TEMPLATES = {
    "RESULTS_RELEASED": dict(flag="results", label="Results released", variables=["Parent name", "Student name", "Term"],
                             text="Dear {{1}}, the {{3}} results for {{2}} are now available. Please sign in to the school portal to view them."),
    "INVOICE_ISSUED": dict(flag="invoice", label="Invoice issued", variables=["Parent name", "Student name", "Invoice number", "Amount due", "Due date"],
                           text="Dear {{1}}, an invoice {{3}} of {{4}} has been issued for {{2}}. Please pay by {{5}}."),
    "PAYMENT_RECEIVED": dict(flag="payment", label="Payment received", variables=["Parent name", "Amount paid", "Invoice number", "Remaining balance"],
                             text="Dear {{1}}, we have received your payment of {{2}} for invoice {{3}}. Remaining balance: {{4}}. Thank you."),
    "FEE_REMINDER": dict(flag="reminder", label="Fee reminder", variables=["Parent name", "Student name", "Balance", "Invoice number"],
                         text="Dear {{1}}, this is a reminder that the school fees balance of {{3}} for {{2}} (invoice {{4}}) is still outstanding. Please pay as soon as you can."),
}
TEST_PARAMS = ["Test", "ZMW 1.00", "TEST-000", "ZMW 0.00"]


def get_settings():
    return WhatsAppSettings.objects.first() or WhatsAppSettings.objects.create()


def school_currency():
    t = Tenant.objects.filter(id=get_current_tenant_id()).first()
    return t.currency if t else "ZMW"


def money(n, currency):
    return f"{currency} {float(n):,.2f}"


def clean(p):
    """WhatsApp rejects empty values, line breaks and long runs of spaces in template variables."""
    return (re.sub(r"\s+", " ", str(p)).strip() or "-")[:900]


def render_preview(text, params):
    return re.sub(r"\{\{(\d+)\}\}", lambda m: params[int(m.group(1)) - 1] if int(m.group(1)) <= len(params) else m.group(0), text)


def person(g):
    return (f"{g.first_name} {g.last_name}".strip() or "Parent")


def recipients(student):
    """Guardians who get messages about a student: the primary (billing) contacts, else every linked guardian."""
    links = list(StudentGuardian.objects.filter(student=student).select_related("guardian"))
    primary = [l.guardian for l in links if l.is_primary]
    return primary or [l.guardian for l in links]


def enqueue(kind, guardian, student, params, dedupe_key, to_override=None):
    """Record one message. Returns (notification, created). (None, False) when WhatsApp is off or this
    event type is switched off. A parent with no usable number, or who opted out, is recorded as SKIPPED
    so the school can see why they were not messaged."""
    cfg = get_settings()
    spec = TEMPLATES["PAYMENT_RECEIVED" if kind == "TEST" else kind]
    if cfg.mode == "OFF" or (kind != "TEST" and not getattr(cfg, "send_" + spec["flag"])):
        return None, False
    params = [clean(p) for p in params]
    status, error = Notification.Status.QUEUED, ""
    if to_override is not None:
        to = to_override
    else:
        to = to_whatsapp_number(guardian.whatsapp_number or guardian.phone, cfg.default_country_code)
        if guardian.whatsapp_opt_out:
            status, error = Notification.Status.SKIPPED, "This parent asked not to receive WhatsApp messages."
        elif to is None:
            status, error = Notification.Status.SKIPPED, "No valid WhatsApp or phone number on file."
    try:
        with transaction.atomic():
            n, created = Notification.objects.get_or_create(dedupe_key=dedupe_key, defaults=dict(
                kind=kind, status=status, guardian=guardian, student=student, to_phone=to or "",
                template_name=getattr(cfg, "tpl_" + spec["flag"]), language=cfg.language, params=params,
                preview=render_preview(spec["text"], params), error=error))
        return n, created
    except Exception:  # never let a messaging problem undo approving results or recording a payment
        log.exception("could not queue notification %s", dedupe_key)
        return None, False


# ---- the events ----
def queue_results_released(student, term):
    out = []
    for g in recipients(student):
        out.append(enqueue("RESULTS_RELEASED", g, student, [person(g), f"{student.first_name} {student.last_name}", f"{term.name} {term.academic_year.name}"],
                           f"results:{student.id}:{term.id}:{g.id}"))
    return out


def queue_invoice_issued(invoice, currency):
    due = invoice.due_date.strftime("%d %B %Y") if invoice.due_date else "the due date"
    st = invoice.student
    return [enqueue("INVOICE_ISSUED", g, st, [person(g), f"{st.first_name} {st.last_name}", invoice.number, money(invoice.total, currency), due],
                    f"invoice:{invoice.id}:{g.id}") for g in recipients(st)]


def queue_payment_received(payment, invoice, balance, currency):
    st = invoice.student
    return [enqueue("PAYMENT_RECEIVED", g, st, [person(g), money(payment.amount, currency), invoice.number, money(balance, currency)],
                    f"payment:{payment.id}:{g.id}") for g in recipients(st)]


def queue_fee_reminder(invoice, balance, currency, week_key):
    st = invoice.student
    return [enqueue("FEE_REMINDER", g, st, [person(g), f"{st.first_name} {st.last_name}", money(balance, currency), invoice.number],
                    f"reminder:{invoice.id}:{g.id}:{week_key}") for g in recipients(st)]


def week_key(today=None):
    y, w, _ = (today or datetime.date.today()).isocalendar()
    return f"{y}-W{w:02d}"

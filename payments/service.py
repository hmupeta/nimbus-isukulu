import datetime
import logging
import re
import uuid
from decimal import ROUND_CEILING, Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from fees.models import Invoice
from fees.services import ZERO
from notifications.phone import to_whatsapp_number
from notifications.service import queue_payment_received, school_currency
from tenancy.context import get_current_tenant_id
from tenancy.models import Tenant

from .gateways import GATEWAYS, REDIRECT_METHODS, GatewayError, select_gateway
from .models import PaymentAttempt, PaymentSettings

log = logging.getLogger(__name__)

METHODS = {
    "MTN_MOMO": ("MTN Mobile Money", "enable_mtn"),
    "AIRTEL_MONEY": ("Airtel Money", "enable_airtel"),
    "ZAMTEL_MONEY": ("Zamtel Kwacha", "enable_zamtel"),
    "CARD": ("Card (Visa / Mastercard)", "enable_card"),
    "STRIPE": ("Card (Stripe)", "enable_stripe"),
    "PAYPAL": ("PayPal", "enable_paypal"),
}
# Zambian mobile prefixes (after 260). The provider routes by number, so we record the operator the number belongs to.
PREFIX = {"96": "MTN_MOMO", "76": "MTN_MOMO", "97": "AIRTEL_MONEY", "77": "AIRTEL_MONEY", "95": "ZAMTEL_MONEY", "75": "ZAMTEL_MONEY"}
MOBILE_MINUTES, CARD_MINUTES, LATE_SUCCESS_HOURS = 10, 30, 24


class PendingExists(Exception):
    def __init__(self, attempt):
        self.attempt = attempt


def get_settings():
    return PaymentSettings.objects.first() or PaymentSettings.objects.create()


def enabled_methods(cfg):
    return [m for m, (_, flag) in METHODS.items() if getattr(cfg, flag)]


def detect_operator(msisdn):
    return PREFIX.get(msisdn[3:5]) if msisdn and msisdn.startswith("260") else None


def paid_total(invoice):
    return sum((p.amount for p in invoice.payments.filter(is_void=False)), ZERO)


def missing_credentials(cfg):
    """What Live mode still needs, given the methods that are switched on."""
    miss = []
    for m in enabled_methods(cfg):
        if m == "MTN_MOMO" and cfg.mtn_provider == "MTN_DIRECT":
            if not (cfg.mtn_subscription_key_enc and cfg.mtn_api_user and cfg.mtn_api_key_enc):
                miss.append("MTN: the subscription key, API user and API key")
        elif m == "AIRTEL_MONEY" and cfg.airtel_provider == "AIRTEL_DIRECT":
            if not (cfg.airtel_client_id and cfg.airtel_client_secret_enc):
                miss.append("Airtel: the client ID and client secret")
        elif m in ("STRIPE", "PAYPAL"):
            ok = cfg.stripe_secret_key_enc if m == "STRIPE" else (cfg.paypal_client_id and cfg.paypal_secret_enc)
            if not ok:
                miss.append("Stripe: the secret key" if m == "STRIPE" else "PayPal: the client ID and secret")
            if not cfg.public_base_url:
                miss.append(f"{METHODS[m][0]}: the school's public website address (it brings parents back after paying)")
            if cfg.intl_rate <= 0:
                miss.append(f"{METHODS[m][0]}: the exchange rate")
        elif not cfg.api_key_enc:
            miss.append(f"{METHODS[m][0]}: the Lipila API key (or switch {METHODS[m][0]} off)")
    return miss


def return_url(cfg, attempt):
    """Where the provider's own payment page sends the parent back to."""
    return f"{cfg.public_base_url}/pay/return?attempt={attempt.id}" if cfg.public_base_url else ""


def callback_url(cfg):
    if not cfg.public_base_url or cfg.mode != "LIVE":
        return None
    t = Tenant.objects.get(id=get_current_tenant_id())
    return f"{cfg.public_base_url}/api/webhooks/payments/{t.slug}/{cfg.webhook_token}"


def initiate(user, invoice, amount, method, phone="", email=""):
    """Start an online payment for a parent. Returns the attempt. Money is NOT recorded here."""
    cfg = get_settings()
    if cfg.mode == "OFF":
        raise ValidationError({"detail": "Online payment is not switched on for this school. Please use the payment instructions."})
    if method not in METHODS or not getattr(cfg, METHODS[method][1]):
        raise ValidationError({"method": "That payment method is not available."})
    try:
        amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValidationError({"amount": "Enter the amount you want to pay."})
    if not amount.is_finite() or amount <= 0:
        raise ValidationError({"amount": "The amount must be more than zero."})
    msisdn = ""
    if method in REDIRECT_METHODS:
        if (method == "CARD" or email) and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email or ""):
            raise ValidationError({"email": "Enter an email address for the receipt."})
    else:
        msisdn = to_whatsapp_number(phone, "260")
        mtn_sandbox = cfg.mode == "LIVE" and method == "MTN_MOMO" and cfg.mtn_provider == "MTN_DIRECT" and cfg.mtn_env == "sandbox"
        if not msisdn or (not mtn_sandbox and (not 12 <= len(msisdn) <= 13 or not msisdn.startswith("260"))):
            raise ValidationError({"phone": "Enter the mobile money number, for example 0977 123 456."})
        method = detect_operator(msisdn) or method
        if not getattr(cfg, METHODS[method][1]):
            raise ValidationError({"method": f"{METHODS[method][0]} payments are not available. Choose another method."})

    # an earlier request for this invoice may already have been answered
    earlier = PaymentAttempt.objects.filter(invoice=invoice, status="PENDING").first()
    if earlier:
        refresh(earlier.id)

    with transaction.atomic():
        inv = Invoice.objects.select_for_update().select_related("student", "term").get(id=invoice.id)
        pend = PaymentAttempt.objects.filter(invoice=inv, status="PENDING").first()
        if pend and pend.expires_at > timezone.now():
            raise PendingExists(pend)
        if pend:
            PaymentAttempt.objects.filter(id=pend.id).update(status="EXPIRED", failure_reason="No answer in time.", completed_at=timezone.now())
        balance = inv.total - paid_total(inv)
        if balance <= 0:
            raise ValidationError({"detail": "This invoice is already paid in full."})
        if amount > balance:
            raise ValidationError({"amount": f"That is more than the balance of {balance:,.2f}."})
        if amount < cfg.min_payment and amount != balance:
            raise ValidationError({"amount": f"The smallest payment is {cfg.min_payment:,.2f}."})
        if not cfg.allow_partial and amount != balance:
            raise ValidationError({"amount": f"This school takes the full balance of {balance:,.2f} in one payment."})
        gw = select_gateway(cfg, method)
        minutes = CARD_MINUTES if method in REDIRECT_METHODS else MOBILE_MINUTES
        charge_currency, charge_amount = "", None
        if method in ("STRIPE", "PAYPAL"):   # neither handles kwacha: charge in the school's chosen currency at the school's rate
            if cfg.intl_rate <= 0:
                raise ValidationError({"detail": "International payments are not ready: the school has not set the exchange rate yet."})
            charge_currency, charge_amount = cfg.intl_currency, (amount / cfg.intl_rate).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
        a = PaymentAttempt.objects.create(
            invoice=inv, amount=amount, currency=school_currency(), method=method, msisdn=msisdn, gateway=gw.name,
            charge_currency=charge_currency, charge_amount=charge_amount,
            reference=str(uuid.uuid4()) if gw.name == "MTN_MOMO" else "SP" + uuid.uuid4().hex[:18].upper(), payer_id=user.id,
            expires_at=timezone.now() + datetime.timedelta(minutes=minutes))

    parts = (user.full_name or "Parent").split()
    customer = {"firstName": " ".join(parts[:-1]) or parts[0], "lastName": parts[-1] if len(parts) > 1 else parts[0],
                "email": email, "phoneNumber": to_whatsapp_number(phone, "260") or "", "country": "ZM", "city": "Lusaka"}
    try:
        res = gw.initiate(a, cfg, callback_url(cfg), customer, return_url(cfg, a))
    except GatewayError as e:
        if e.permanent:
            return settle(a.id, "FAILED", str(e))
        if method in REDIRECT_METHODS:  # no payment page was created, so there is nothing to wait for
            return settle(a.id, "FAILED", "The payment page could not be opened. Nothing was charged. Please try again.")
        PaymentAttempt.objects.filter(id=a.id).update(note="Waiting for confirmation from the payment provider.")
        return PaymentAttempt.objects.select_related("invoice__student").get(id=a.id)
    PaymentAttempt.objects.filter(id=a.id).update(provider_ref=res.provider_ref[:120], checkout_url=res.checkout_url)
    if res.status in ("SUCCEEDED", "FAILED"):
        return settle(a.id, res.status, res.message, res.provider_ref)
    return PaymentAttempt.objects.select_related("invoice__student").get(id=a.id)


def settle(attempt_id, new_status, message="", provider_ref=""):
    """The ONLY place money is recorded. Safe to call any number of times, from any path."""
    with transaction.atomic():
        a = PaymentAttempt.objects.select_for_update().get(id=attempt_id)
        now = timezone.now()
        if provider_ref and (not a.provider_ref or new_status == "SUCCEEDED"):
            a.provider_ref = provider_ref[:120]   # on success keep the provider's FINAL transaction id: that is what its statements show
        if new_status == "SUCCEEDED" and a.status in ("PENDING", "EXPIRED") and a.payment_id is None:
            from fees.models import Payment
            inv = Invoice.objects.select_for_update().select_related("student", "term").get(id=a.invoice_id)
            before = paid_total(inv)
            pay = Payment.objects.create(invoice=inv, amount=a.amount, method=a.method, reference=(a.provider_ref or a.reference)[:100],
                                         received_on=timezone.localdate(), recorded_by_id=a.payer_id)
            after = inv.total - before - a.amount
            a.status, a.payment, a.completed_at, a.failure_reason = "SUCCEEDED", pay, now, ""
            if after < 0:
                a.note = (f"Overpaid by {abs(after):,.2f}: the invoice was settled another way before this payment arrived. "
                          "Refund it, or keep it as credit.")
            a.save()
            queue_payment_received(pay, inv, max(after, ZERO), school_currency())
        elif new_status == "FAILED" and a.status == "PENDING":
            a.status, a.failure_reason, a.completed_at = "FAILED", (message or "The payment was not completed.")[:300], now
            a.save()
        else:
            a.save()
    return PaymentAttempt.objects.select_related("invoice__student").get(id=attempt_id)


def refresh(attempt_id, force=False):
    """Ask the provider where a payment stands and settle it if it has finished. The provider's answer is the
    only thing trusted: never a callback body, never the browser."""
    a = PaymentAttempt.objects.select_related("invoice").get(id=attempt_id)
    if a.status not in ("PENDING", "EXPIRED"):
        return a
    now = timezone.now()
    if not force and a.last_checked_at and (now - a.last_checked_at).total_seconds() < 2:
        return a
    gw = GATEWAYS.get(a.gateway)
    try:
        res = gw.check(a, get_settings())
    except GatewayError as e:
        log.warning("payment check failed for %s: %s", a.reference, e)
        PaymentAttempt.objects.filter(id=a.id).update(last_checked_at=now)
        return a
    PaymentAttempt.objects.filter(id=a.id).update(last_checked_at=now)
    if res.status == "SUCCEEDED" or (res.status == "FAILED" and a.status == "PENDING"):
        return settle(a.id, res.status, res.message, res.provider_ref)
    if a.status == "PENDING" and a.expires_at < now:
        PaymentAttempt.objects.filter(id=a.id, status="PENDING").update(status="EXPIRED", failure_reason="No answer from the phone in time.", completed_at=now)
    return PaymentAttempt.objects.select_related("invoice__student").get(id=a.id)


def cancel(attempt):
    PaymentAttempt.objects.filter(id=attempt.id, status="PENDING").update(
        status="EXPIRED", failure_reason="Cancelled by the payer.", completed_at=timezone.now())
    return PaymentAttempt.objects.select_related("invoice__student").get(id=attempt.id)


def reconcile_school():
    """Background pass for the school in context: finish payments whose browser was closed, expire silent ones, and
    keep watching recently expired ones for a late approval. Runs even when online payment is switched OFF,
    because money already in flight must still be recorded."""
    now = timezone.now()
    counts = {"settled": 0, "failed": 0, "expired": 0}
    qs = PaymentAttempt.objects.filter(Q(status="PENDING") | Q(status="EXPIRED", expires_at__gte=now - datetime.timedelta(hours=LATE_SUCCESS_HOURS)))
    for a in list(qs):
        wait = 60 if a.status == "PENDING" else 300
        if a.last_checked_at and (now - a.last_checked_at).total_seconds() < wait:
            continue
        before = a.status
        after = refresh(a.id, force=True).status
        if after == "SUCCEEDED":
            counts["settled"] += 1
        elif after == "FAILED":
            counts["failed"] += 1
        elif before == "PENDING" and after == "EXPIRED":
            counts["expired"] += 1
    return counts

"""Onboarding and renewal payments: a school's admin pays a PLATFORM invoice by mobile money, card or PayPal.
Money is recorded only after the provider confirms. Uses the same provider classes as parent payments,
configured with the PLATFORM's own accounts (billing/platform.py)."""
import datetime
import re
import uuid
from decimal import ROUND_CEILING, Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from notifications.phone import to_whatsapp_number
from payments.gateways import GATEWAYS, REDIRECT_METHODS, GatewayError

from . import service
from .models import SchoolSubscription, SubscriptionAttempt, SubscriptionInvoice, SubscriptionPayment
from .platform import platform_cfg

METHODS = {"MTN_MOMO": "MTN Mobile Money", "AIRTEL_MONEY": "Airtel Money", "STRIPE": "Card (Stripe)", "PAYPAL": "PayPal"}
PAY_METHOD = {"MTN_MOMO": "MOMO", "AIRTEL_MONEY": "MOMO", "STRIPE": "STRIPE", "PAYPAL": "PAYPAL"}
MOBILE_MINUTES, REDIRECT_MINUTES = 10, 30


class PendingExists(Exception):
    def __init__(self, attempt):
        self.attempt = attempt


def enabled_methods(cfg=None):
    cfg = cfg or platform_cfg()
    if cfg.mode == "OFF":
        return []
    out = []
    if cfg.mode == "TEST" or (cfg.mtn_subscription_key_enc and cfg.mtn_api_user and cfg.mtn_api_key_enc):
        out.append("MTN_MOMO")
    if cfg.mode == "TEST" or (cfg.airtel_client_id and cfg.airtel_client_secret_enc):
        out.append("AIRTEL_MONEY")
    if cfg.intl_rate > 0 and (cfg.mode == "TEST" or (cfg.stripe_secret_key_enc and cfg.public_base_url)):
        out.append("STRIPE")
    if cfg.intl_rate > 0 and (cfg.mode == "TEST" or (cfg.paypal_client_id and cfg.paypal_secret_enc and cfg.public_base_url)):
        out.append("PAYPAL")
    return out


def charge_for(method, amount, cfg):
    if method in ("STRIPE", "PAYPAL"):
        if cfg.intl_rate <= 0:
            raise ValidationError({"detail": "Card and PayPal payments are not ready: the exchange rate is not set."})
        return cfg.intl_currency, (amount / cfg.intl_rate).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
    return "", None


def get(attempt_id):
    return SubscriptionAttempt.objects.select_related("invoice").get(id=attempt_id)


def initiate(user, invoice, method, phone="", email=""):
    cfg = platform_cfg()
    if cfg.mode == "OFF":
        raise ValidationError({"detail": "Online payment is not switched on yet. Please pay by mobile money or bank transfer using the details shown."})
    if method not in METHODS or method not in enabled_methods(cfg):
        raise ValidationError({"method": "That payment method is not available."})
    if invoice.status == SubscriptionInvoice.Status.PAID:
        raise ValidationError({"detail": f"{invoice.number} is already paid."})
    msisdn = ""
    if method in ("STRIPE", "PAYPAL"):
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email or ""):
            raise ValidationError({"email": "Enter an email address for the receipt."})
    else:
        msisdn = to_whatsapp_number(phone, "260") or ""
        sandbox = cfg.mode == "LIVE" and method == "MTN_MOMO" and cfg.mtn_env == "sandbox"
        if not msisdn or (not sandbox and not (len(msisdn) == 12 and msisdn.startswith("260"))):
            raise ValidationError({"phone": "Enter the mobile money number, for example 0977 123 456."})
    with transaction.atomic():
        inv = SubscriptionInvoice.objects.select_for_update().get(id=invoice.id)
        pend = SubscriptionAttempt.objects.filter(invoice=inv, status="PENDING").first()
        if pend and pend.expires_at > timezone.now():
            raise PendingExists(pend)
        if pend:
            SubscriptionAttempt.objects.filter(id=pend.id).update(status="EXPIRED", failure_reason="No answer in time.", completed_at=timezone.now())
        charge_currency, charge_amount = charge_for(method, inv.amount, cfg)
        gw = GATEWAYS["SIMULATOR"] if cfg.mode == "TEST" else GATEWAYS[method]
        minutes = REDIRECT_MINUTES if method in ("STRIPE", "PAYPAL") else MOBILE_MINUTES
        a = SubscriptionAttempt.objects.create(
            invoice=inv, amount=inv.amount, currency="ZMW", charge_currency=charge_currency, charge_amount=charge_amount,
            method=method, msisdn=msisdn, gateway=gw.name, reference=str(uuid.uuid4()), payer_id=user.id,
            expires_at=timezone.now() + datetime.timedelta(minutes=minutes))
    return_url = f"{cfg.public_base_url}/billing?attempt={a.id}" if cfg.public_base_url else ""
    customer = {"email": email, "phoneNumber": msisdn, "firstName": (user.full_name or "School").split()[0], "lastName": "Admin", "country": "ZM", "city": "Lusaka"}
    try:
        res = gw.initiate(a, cfg, None, customer, return_url)
    except GatewayError as e:
        if e.permanent or method in REDIRECT_METHODS:
            return settle(a.id, "FAILED", str(e))
        SubscriptionAttempt.objects.filter(id=a.id).update(note="Waiting for confirmation from the provider.")
        return get(a.id)
    SubscriptionAttempt.objects.filter(id=a.id).update(provider_ref=res.provider_ref[:120], checkout_url=res.checkout_url)
    if res.status in ("SUCCEEDED", "FAILED"):
        return settle(a.id, res.status, res.message, res.provider_ref)
    return get(a.id)


def refresh(attempt_id, force=False):
    a = get(attempt_id)
    if a.status not in ("PENDING", "EXPIRED"):
        return a
    cfg = platform_cfg()
    gw = GATEWAYS.get(a.gateway)
    now = timezone.now()
    try:
        res = gw.check(a, cfg)
    except GatewayError:
        SubscriptionAttempt.objects.filter(id=a.id).update(last_checked_at=now)
        return get(a.id)
    SubscriptionAttempt.objects.filter(id=a.id).update(last_checked_at=now)
    if res.status == "SUCCEEDED" or (res.status == "FAILED" and a.status == "PENDING"):
        return settle(a.id, res.status, res.message, res.provider_ref)
    if a.status == "PENDING" and a.expires_at < now:
        SubscriptionAttempt.objects.filter(id=a.id, status="PENDING").update(status="EXPIRED", failure_reason="No answer from the phone in time.", completed_at=now)
    return get(a.id)


def settle(attempt_id, status, message="", provider_ref=""):
    """The ONLY place a platform payment is recorded. Safe to call repeatedly."""
    today, now = timezone.localdate(), timezone.now()
    with transaction.atomic():
        a = SubscriptionAttempt.objects.select_for_update().select_related("invoice").get(id=attempt_id)
        if provider_ref and (not a.provider_ref or status == "SUCCEEDED"):
            a.provider_ref = provider_ref[:120]
        if status == "SUCCEEDED" and a.status in ("PENDING", "EXPIRED") and a.payment_id is None:
            inv = SubscriptionInvoice.objects.select_for_update().get(id=a.invoice_id)
            ref = (a.provider_ref or a.reference)[:100]
            if SubscriptionPayment.objects.filter(reference=ref).exists():
                a.status, a.failure_reason, a.completed_at = "FAILED", "This payment reference was already recorded.", now
            elif inv.status == SubscriptionInvoice.Status.PAID:
                a.status, a.completed_at = "FAILED", now
                a.failure_reason = "This invoice was already paid another way."
                a.note = "The provider reports money was received. Refund it through the provider and record why."
            else:
                pay = SubscriptionPayment.objects.create(invoice=inv, amount=inv.amount, method=PAY_METHOD[a.method], reference=ref, received_on=today)
                inv.status, inv.paid_at = SubscriptionInvoice.Status.PAID, now
                inv.save()
                if inv.kind == SubscriptionInvoice.Kind.TERM:
                    sub, _ = SchoolSubscription.objects.get_or_create(defaults={"trial_ends": today + datetime.timedelta(days=service.TRIAL_DAYS)})
                    start = max(today, sub.paid_through or today)
                    sub.paid_through = start + datetime.timedelta(days=service.TERM_DAYS)
                    sub.save()
                a.status, a.payment, a.completed_at, a.failure_reason = "SUCCEEDED", pay, now, ""
        elif status == "FAILED" and a.status == "PENDING":
            a.status, a.failure_reason, a.completed_at = "FAILED", (message or "The payment was not completed.")[:300], now
        a.save()
    return get(attempt_id)


def cancel(attempt):
    SubscriptionAttempt.objects.filter(id=attempt.id, status="PENDING").update(status="EXPIRED", failure_reason="Cancelled.", completed_at=timezone.now())
    return get(attempt.id)


def reconcile_school():
    """Background pass for the school in context: confirm finished payments whose page was closed, expire silent ones."""
    counts = {"settled": 0, "failed": 0, "expired": 0}
    now = timezone.now()
    for a in list(SubscriptionAttempt.objects.filter(status="PENDING")):
        if a.last_checked_at and (now - a.last_checked_at).total_seconds() < 60:
            continue
        after = refresh(a.id, force=True).status
        if after == "SUCCEEDED":
            counts["settled"] += 1
        elif after == "FAILED":
            counts["failed"] += 1
        elif after == "EXPIRED":
            counts["expired"] += 1
    return counts

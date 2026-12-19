"""The PLATFORM's own payment accounts (Nimbus iSukulu's MTN, Airtel, Stripe and PayPal), read from the server's
environment file. They are never stored in the database, so no school's data can reach them.
The gateway classes read encrypted fields, so values are encrypted here in memory, exactly as school credentials are."""
import os
import types
from decimal import Decimal, InvalidOperation

from tenancy.secrets import encrypt


def _env(name, default=""):
    return os.environ.get(name, default).strip()


def _enc(name):
    v = _env(name)
    return encrypt(v) if v else ""


def platform_cfg():
    try:
        rate = Decimal(_env("PLATFORM_INTL_RATE", "0") or "0")
    except InvalidOperation:
        rate = Decimal("0")
    return types.SimpleNamespace(
        mode=_env("PLATFORM_PAY_MODE", "OFF").upper(),          # OFF, TEST (simulator) or LIVE
        mtn_env=_env("PLATFORM_MTN_ENV", "sandbox"),
        mtn_subscription_key_enc=_enc("PLATFORM_MTN_SUBSCRIPTION_KEY"),
        mtn_api_user=_env("PLATFORM_MTN_API_USER"),
        mtn_api_key_enc=_enc("PLATFORM_MTN_API_KEY"),
        airtel_env=_env("PLATFORM_AIRTEL_ENV", "uat"),
        airtel_client_id=_env("PLATFORM_AIRTEL_CLIENT_ID"),
        airtel_client_secret_enc=_enc("PLATFORM_AIRTEL_CLIENT_SECRET"),
        stripe_secret_key_enc=_enc("PLATFORM_STRIPE_SECRET_KEY"),
        paypal_env=_env("PLATFORM_PAYPAL_ENV", "sandbox"),
        paypal_client_id=_env("PLATFORM_PAYPAL_CLIENT_ID"),
        paypal_secret_enc=_enc("PLATFORM_PAYPAL_SECRET"),
        api_key_enc="", lipila_env="SANDBOX",
        public_base_url=_env("PLATFORM_PUBLIC_URL").rstrip("/"),
        intl_currency=_env("PLATFORM_INTL_CURRENCY", "USD").upper(),
        intl_rate=rate,
    )

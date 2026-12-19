"""The only file that talks to a payment provider. Add another provider by writing another class with the
same three methods (initiate, check, verify_webhook) and registering it in GATEWAYS."""
import base64
import hashlib
import hmac
import json
import os
import threading
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from tenancy.secrets import decrypt


class GatewayError(Exception):
    def __init__(self, message, permanent=False):
        super().__init__(message)
        self.permanent = permanent  # True: the provider refused the request; retrying the same request cannot help


@dataclass
class Initiated:
    status: str                  # PENDING | SUCCEEDED | FAILED
    provider_ref: str = ""
    message: str = ""
    checkout_url: str = ""


@dataclass
class Checked:
    status: str                  # PENDING | SUCCEEDED | FAILED
    message: str = ""
    provider_ref: str = ""


_OK = {"successful", "success", "succeeded", "completed", "paid"}
_BAD = {"failed", "declined", "rejected", "cancelled", "canceled", "expired", "reversed"}


def map_status(raw):
    """Only the STATUS field decides. Words in a 'message' (e.g. 'Transaction Successful' on a pending reply) never do."""
    s = str(raw or "").strip().lower()
    return "SUCCEEDED" if s in _OK else "FAILED" if s in _BAD else "PENDING"


def _http(method, url, headers, body=None, timeout=20, form=None):
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
    else:
        data = json.dumps(body).encode() if body is not None else (b"" if method == "POST" else None)
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise GatewayError(f"Could not reach the payment provider: {e}"[:290], permanent=False)
    except ValueError:
        raise GatewayError("The payment provider gave an unreadable reply.", permanent=False)


def _msg(data, default):
    for k in ("message", "error", "detail", "description"):
        v = data.get(k) if isinstance(data, dict) else None
        if isinstance(v, str) and v.strip():
            return v.strip()[:280]
    return default


REDIRECT_METHODS = ('CARD', 'STRIPE', 'PAYPAL')   # the parent leaves for the provider's own page


class SimulatorGateway:
    """Test mode: behaves like a mobile-money prompt, with no money and no network. The LAST DIGITS of the phone
    number choose the outcome, so staff can rehearse every case: ...404 or ...002 fails, ...500 or ...003 never
    answers, anything else (for example ...111) succeeds the first time it is checked."""
    name = "SIMULATOR"

    def initiate(self, a, cfg, callback_url=None, customer=None, return_url=None):
        if a.method in REDIRECT_METHODS:
            return Initiated("PENDING", f"sim-{a.reference}", "Simulated card page", checkout_url=f"/pay/simulated/{a.id}")
        return Initiated("PENDING", f"sim-{a.reference}", "Simulated payment request sent")

    def check(self, a, cfg):
        if a.method in REDIRECT_METHODS:
            return Checked("PENDING")  # completed by the simulated card page
        end = (a.msisdn or "")[-3:]
        if end in ("404", "002"):
            return Checked("FAILED", "Insufficient funds (simulated)")
        if end in ("500", "003"):
            return Checked("PENDING")
        return Checked("SUCCEEDED", provider_ref=f"SIM-{a.reference}")

    def verify_webhook(self, cfg, headers, body):
        return False


class LipilaGateway:
    """Lipila (Zambia): MTN, Airtel and Zamtel mobile money, and card. Built from the request formats used by
    independent open-source integrations; CONFIRM against your own Lipila dashboard documentation and sandbox."""
    name = "LIPILA"
    DEFAULT_BASE = {"SANDBOX": "https://api.lipila.dev", "LIVE": "https://blz.lipila.io"}

    def _base(self, cfg):
        return os.environ.get("LIPILA_API_BASE", self.DEFAULT_BASE.get(cfg.lipila_env, self.DEFAULT_BASE["SANDBOX"])).rstrip("/")

    def _key(self, cfg):
        k = decrypt(cfg.api_key_enc)
        if not k:
            raise GatewayError("The payment provider API key is not set. The school admin must add it under Online payments > Setup.", permanent=True)
        return k

    def initiate(self, a, cfg, callback_url=None, customer=None, return_url=None):
        key = self._key(cfg)
        payload = {"referenceId": a.reference, "amount": float(a.amount), "currency": a.currency,
                   "narration": f"School fees {a.invoice.number}"[:60]}
        headers = {"x-api-key": key, "Content-Type": "application/json"}
        if callback_url:
            headers["callbackUrl"] = callback_url
        if a.method == "CARD":
            payload["customerInfo"] = customer or {}
            path = os.environ.get("LIPILA_CARD_PATH", "/api/v1/collections/card")
        else:
            payload["accountNumber"] = a.msisdn
            path = "/api/v1/collections/mobile-money"
        code, data = _http("POST", self._base(cfg) + path, headers, payload)
        if code in (200, 201, 202):
            ref = str(data.get("externalId") or data.get("identifier") or data.get("referenceId") or "")
            url = str(data.get("cardRedirectionUrl") or data.get("checkoutUrl") or "")
            return Initiated(map_status(data.get("status")), ref, _msg(data, ""), url)
        if code in (401, 403):
            raise GatewayError("The payment provider rejected the API key. The school admin must check it under Online payments > Setup.", permanent=True)
        if 400 <= code < 500:
            raise GatewayError(_msg(data, f"The payment provider refused the request (HTTP {code})."), permanent=True)
        raise GatewayError(f"The payment provider is unavailable (HTTP {code}).", permanent=False)

    def check(self, a, cfg):
        key = self._key(cfg)
        url = f"{self._base(cfg)}/api/v1/collections/check-status?" + urllib.parse.urlencode({"referenceId": a.reference})
        code, data = _http("GET", url, {"x-api-key": key})  # no Content-Type on this GET: Lipila rejects it
        if code == 404:
            return Checked("PENDING", "The provider does not know this payment yet.")
        if code in (401, 403):
            raise GatewayError("The payment provider rejected the API key.", permanent=True)
        if code != 200:
            raise GatewayError(f"The payment provider is unavailable (HTTP {code}).", permanent=False)
        st = map_status(data.get("status"))
        return Checked(st, _msg(data, "") if st != "SUCCEEDED" else "", str(data.get("externalId") or data.get("identifier") or ""))

    def verify_webhook(self, cfg, headers, body, tolerance=300, now=None):
        """Standard-webhooks style: HMAC-SHA256 over '<id>.<timestamp>.<body>', secret is base64."""
        secret = decrypt(cfg.webhook_secret_enc)
        if not secret:
            return None  # no secret configured: the caller relies on asking the provider instead
        wid, ts, sig = headers.get("webhook-id"), headers.get("webhook-timestamp"), headers.get("webhook-signature")
        if not (wid and ts and sig):
            return False
        try:
            if abs((now or time.time()) - int(ts)) > tolerance:
                return False
        except ValueError:
            return False
        secret = secret[6:] if secret.startswith("whsec_") else secret
        try:
            key = base64.b64decode(secret, validate=True)
        except ValueError:
            key = secret.encode()
        expected = base64.b64encode(hmac.new(key, f"{wid}.{ts}.".encode() + body, hashlib.sha256).digest()).decode()
        return any(hmac.compare_digest(expected, part[3:]) for part in sig.split() if part.startswith("v1,"))


# ---------------------------------------------------------------------------------------------------------------
_TOKENS = {}
_TOKEN_LOCK = threading.Lock()


def _fp(*parts):
    """A short fingerprint of the credentials, so a cached token is never reused after the credentials change."""
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]

MTN_REASONS = {
    "NOT_ENOUGH_FUNDS": "There is not enough money in the MTN wallet.",
    "APPROVAL_REJECTED": "The payment was declined on the phone.",
    "PAYER_NOT_FOUND": "That number is not registered for MTN Mobile Money.",
    "PAYER_LIMIT_REACHED": "The wallet has reached its transaction limit.",
    "EXPIRED": "The request expired before it was approved.",
    "TRANSACTION_CANCELED": "The payment was cancelled.",
    "PAYEE_NOT_ALLOWED_TO_RECEIVE": "The school's MTN account cannot receive this payment. Please tell the school.",
    "NOT_ALLOWED": "MTN did not allow this payment.",
    "INVALID_CURRENCY": "MTN rejected the currency. Please tell the school.",
}
_MTN_NOT_FINAL = {"SERVICE_UNAVAILABLE", "INTERNAL_PROCESSING_ERROR"}  # MTN could not tell: keep watching, never call it failed


def _mtn_reason(data):
    r = data.get("reason")
    code = (r.get("code") if isinstance(r, dict) else r) or ""
    return str(code).strip().upper(), (r.get("message") if isinstance(r, dict) else "") or ""


def _amount(a):
    return str(int(a)) if a == a.to_integral_value() else f"{a:.2f}"


class MtnMomoGateway:
    """MTN Mobile Money 'Collections' API, connected directly to MTN (no aggregator).
    Sandbox: https://sandbox.momodeveloper.mtn.com (always EUR, MTN's test phone numbers).
    Production (Zambia): https://proxy.momoapi.mtn.com, target environment 'mtnzambia', currency ZMW.
    MTN does not sign its callbacks, so a callback is only ever a nudge: we always ask MTN for the real status."""
    name = "MTN_MOMO"
    SANDBOX, PRODUCTION = "https://sandbox.momodeveloper.mtn.com", "https://proxy.momoapi.mtn.com"

    def base(self, cfg):
        return os.environ.get("MTN_MOMO_API_BASE", self.SANDBOX if cfg.mtn_env == "sandbox" else self.PRODUCTION).rstrip("/")

    def creds(self, cfg):
        sub, user, key = decrypt(cfg.mtn_subscription_key_enc), cfg.mtn_api_user, decrypt(cfg.mtn_api_key_enc)
        if not (sub and user and key):
            raise GatewayError("MTN is not fully set up. The school admin must add the subscription key, API user and API key under Online payments > Setup.", permanent=True)
        return sub, user, key

    def token(self, cfg, fresh=False):
        sub, user, key = self.creds(cfg)
        ck, now = (self.base(cfg), user, _fp(key, sub)), time.time()   # tied to the exact credentials: a changed key takes effect at once
        with _TOKEN_LOCK:
            t = _TOKENS.get(ck)
            if t and not fresh and t[1] > now + 60:
                return t[0]
        basic = base64.b64encode(f"{user}:{key}".encode()).decode()
        code, data = _http("POST", self.base(cfg) + "/collection/token/", {"Authorization": f"Basic {basic}", "Ocp-Apim-Subscription-Key": sub})
        if code == 200 and data.get("access_token"):
            with _TOKEN_LOCK:
                _TOKENS[ck] = (data["access_token"], now + int(data.get("expires_in") or 3600))
            return data["access_token"]
        if code in (400, 401, 403):
            raise GatewayError("MTN rejected the subscription key, API user or API key. Check them under Online payments > Setup.", permanent=True)
        raise GatewayError(f"MTN is unavailable (HTTP {code}).", permanent=False)

    def _call(self, cfg, method, path, extra=None, body=None):
        sub = self.creds(cfg)[0]
        for attempt in (1, 2):  # an expired token earns exactly one automatic retry with a fresh one
            headers = {"Authorization": f"Bearer {self.token(cfg, fresh=attempt == 2)}", "X-Target-Environment": cfg.mtn_env, "Ocp-Apim-Subscription-Key": sub}
            if body is not None:
                headers["Content-Type"] = "application/json"
            headers.update(extra or {})
            code, data = _http(method, self.base(cfg) + path, headers, body)
            if code == 401 and attempt == 1:
                continue
            return code, data

    def initiate(self, a, cfg, callback_url=None, customer=None, return_url=None):
        sandbox = cfg.mtn_env == "sandbox"
        payload = {"amount": _amount(a.amount), "currency": "EUR" if sandbox else a.currency, "externalId": a.reference,
                   "payer": {"partyIdType": "MSISDN", "partyId": a.msisdn},
                   "payerMessage": f"School fees {a.invoice.number}"[:150], "payeeNote": a.reference}
        extra = {"X-Reference-Id": a.reference}   # a.reference is a UUID for MTN attempts, so a lost reply can be re-checked safely
        if callback_url and not sandbox:          # sandbox callbacks need a pre-registered host: we poll instead
            extra["X-Callback-Url"] = callback_url
        code, data = self._call(cfg, "POST", "/collection/v1_0/requesttopay", extra, payload)
        if code in (200, 201, 202, 409):          # 409: this reference already exists, i.e. an earlier try got through
            return Initiated("PENDING", "", "Payment request sent")
        if 400 <= code < 500:
            c, m = _mtn_reason(data) if "reason" in data else (str(data.get("code", "")), "")
            raise GatewayError(MTN_REASONS.get(c) or _msg(data, f"MTN refused the request (HTTP {code})."), permanent=True)
        raise GatewayError(f"MTN is unavailable (HTTP {code}).", permanent=False)

    def check(self, a, cfg):
        code, data = self._call(cfg, "GET", f"/collection/v1_0/requesttopay/{a.reference}")
        if code == 404:
            return Checked("PENDING", "MTN does not know this payment yet.")
        if code in (401, 403):
            raise GatewayError("MTN rejected the credentials.", permanent=True)
        if code != 200:
            raise GatewayError(f"MTN is unavailable (HTTP {code}).", permanent=False)
        status = str(data.get("status") or "").upper()
        if status == "SUCCESSFUL":
            return Checked("SUCCEEDED", "", str(data.get("financialTransactionId") or ""))
        if status == "FAILED":
            c, m = _mtn_reason(data)
            if c in _MTN_NOT_FINAL:
                return Checked("PENDING", "MTN could not process this yet.")
            return Checked("FAILED", MTN_REASONS.get(c) or m or "The payment was not completed.")
        return Checked("PENDING")

    def verify_webhook(self, cfg, headers, body):
        return None  # MTN does not sign callbacks; the caller asks MTN instead

    # --- helpers for the admin screen
    def provision_sandbox(self, cfg, subscription_key, callback_host="localhost"):
        """Sandbox only: ask MTN for a throw-away API user and key (MTN's own provisioning API)."""
        user = str(uuid.uuid4())
        h = {"Ocp-Apim-Subscription-Key": subscription_key, "X-Reference-Id": user, "Content-Type": "application/json"}
        code, data = _http("POST", f"{self.base(cfg)}/v1_0/apiuser", h, {"providerCallbackHost": callback_host})
        if code in (401, 403):
            raise GatewayError("MTN rejected the subscription key. Copy the PRIMARY key of the Collections product from your MTN developer profile.", permanent=True)
        if code not in (200, 201):
            raise GatewayError(_msg(data, f"MTN could not create the sandbox API user (HTTP {code})."), permanent=code < 500)
        code, data = _http("POST", f"{self.base(cfg)}/v1_0/apiuser/{user}/apikey", {"Ocp-Apim-Subscription-Key": subscription_key})
        if code not in (200, 201) or not data.get("apiKey"):
            raise GatewayError(_msg(data, f"MTN could not create the sandbox API key (HTTP {code})."), permanent=code < 500)
        return user, data["apiKey"]

    def test_connection(self, cfg):
        self.token(cfg, fresh=True)
        return f"Connected to MTN ({'sandbox' if cfg.mtn_env == 'sandbox' else cfg.mtn_env}) as API user {cfg.mtn_api_user[:8]}…"


class AirtelMoneyGateway:
    """Airtel Money Open API ('USSD push' collections), connected directly to Airtel (no aggregator).
    UAT: https://openapiuat.airtel.africa   Production: https://openapi.airtel.africa   (Zambia: X-Country ZM, X-Currency ZMW).
    Airtel's callbacks are configured in its developer portal and are only ever a nudge: we always ask Airtel for the status."""
    name = "AIRTEL_MONEY"
    UAT, PRODUCTION = "https://openapiuat.airtel.africa", "https://openapi.airtel.africa"
    OK, BAD = {"TS"}, {"TF", "TE"}      # TS success, TF failed, TE expired; TA (ambiguous) and TIP (in progress) keep waiting

    def base(self, cfg):
        return os.environ.get("AIRTEL_API_BASE", self.UAT if cfg.airtel_env == "uat" else self.PRODUCTION).rstrip("/")

    def creds(self, cfg):
        cid, secret = cfg.airtel_client_id, decrypt(cfg.airtel_client_secret_enc)
        if not (cid and secret):
            raise GatewayError("Airtel is not fully set up. The school admin must add the client ID and client secret under Online payments > Setup.", permanent=True)
        return cid, secret

    def token(self, cfg, fresh=False):
        cid, secret = self.creds(cfg)
        ck, now = (self.base(cfg), cid, _fp(secret)), time.time()
        with _TOKEN_LOCK:
            t = _TOKENS.get(ck)
            if t and not fresh and t[1] > now + 30:
                return t[0]
        code, data = _http("POST", self.base(cfg) + "/auth/oauth2/token", {"Content-Type": "application/json", "Accept": "*/*"},
                           {"client_id": cid, "client_secret": secret, "grant_type": "client_credentials"})
        if code == 200 and data.get("access_token"):
            with _TOKEN_LOCK:
                _TOKENS[ck] = (data["access_token"], now + int(data.get("expires_in") or 180))
            return data["access_token"]
        if code in (400, 401, 403):
            raise GatewayError("Airtel rejected the client ID or client secret. Check them under Online payments > Setup.", permanent=True)
        raise GatewayError(f"Airtel is unavailable (HTTP {code}).", permanent=False)

    def _call(self, cfg, method, path, body=None):
        for attempt in (1, 2):
            headers = {"Authorization": f"Bearer {self.token(cfg, fresh=attempt == 2)}", "X-Country": "ZM", "X-Currency": "ZMW", "Accept": "*/*"}
            if body is not None:
                headers["Content-Type"] = "application/json"
            code, data = _http(method, self.base(cfg) + path, headers, body)
            if code == 401 and attempt == 1:
                continue
            return code, data

    def initiate(self, a, cfg, callback_url=None, customer=None, return_url=None):
        local = a.msisdn[3:] if a.msisdn.startswith("260") else a.msisdn   # Airtel wants the number WITHOUT the country code
        body = {"reference": f"School fees {a.invoice.number}"[:60],
                "subscriber": {"country": "ZM", "currency": a.currency, "msisdn": local},
                "transaction": {"amount": float(a.amount) if a.amount != a.amount.to_integral_value() else int(a.amount),
                                "country": "ZM", "currency": a.currency, "id": a.reference}}
        code, data = self._call(cfg, "POST", "/merchant/v1/payments/", body)
        st = data.get("status") if isinstance(data.get("status"), dict) else {}
        if code in (200, 201, 202) and st.get("success") is not False:
            return Initiated("PENDING", "", "Payment request sent")
        if code in (200, 201, 202) or 400 <= code < 500:
            raise GatewayError(str(st.get("message") or _msg(data, f"Airtel refused the request (HTTP {code}).")), permanent=True)
        raise GatewayError(f"Airtel is unavailable (HTTP {code}).", permanent=False)

    def check(self, a, cfg):
        code, data = self._call(cfg, "GET", f"/standard/v1/payments/{a.reference}")
        if code in (401, 403):
            raise GatewayError("Airtel rejected the credentials.", permanent=True)
        if code == 404:
            return Checked("PENDING", "Airtel does not know this payment yet.")
        if code >= 500 or code == 429:
            raise GatewayError(f"Airtel is unavailable (HTTP {code}).", permanent=False)
        tx = ((data.get("data") or {}).get("transaction") or {}) if isinstance(data, dict) else {}
        status = str(tx.get("status") or "").upper()
        if status in self.OK:
            return Checked("SUCCEEDED", "", str(tx.get("airtel_money_id") or ""))
        if status in self.BAD:
            return Checked("FAILED", str(tx.get("message") or "The payment was not completed."))
        return Checked("PENDING")

    def verify_webhook(self, cfg, headers, body):
        return None

    def test_connection(self, cfg):
        self.token(cfg, fresh=True)
        return f"Connected to Airtel Money ({'testing' if cfg.airtel_env == 'uat' else 'production'})."


class StripeGateway:
    """Stripe Checkout (Stripe's own hosted payment page). Needs a Stripe account in a country Stripe supports.
    The parent leaves for Stripe and returns to /pay/return. Success is only ever taken from Stripe's own record."""
    name = "STRIPE"
    BASE = "https://api.stripe.com"

    def base(self):
        return os.environ.get("STRIPE_API_BASE", self.BASE).rstrip("/")

    def key(self, cfg):
        k = decrypt(cfg.stripe_secret_key_enc)
        if not k:
            raise GatewayError("Stripe is not set up. The school admin must add the Stripe secret key under Online payments > Setup.", permanent=True)
        return k

    def initiate(self, a, cfg, callback_url=None, customer=None, return_url=None):
        if not return_url:
            raise GatewayError("The school's public website address is not set (Online payments > Setup). Stripe needs it to bring parents back.", permanent=True)
        form = {"mode": "payment", "success_url": return_url, "cancel_url": return_url + "&cancelled=1",
                "line_items[0][quantity]": "1", "line_items[0][price_data][currency]": a.charge_currency.lower(),
                "line_items[0][price_data][unit_amount]": str(int(a.charge_amount * 100)),
                "line_items[0][price_data][product_data][name]": f"School fees {a.invoice.number}",
                "client_reference_id": a.reference, "metadata[attempt]": a.reference, "metadata[invoice]": a.invoice.number,
                "expires_at": str(int(time.time()) + 31 * 60)}
        if customer and customer.get("email"):
            form["customer_email"] = customer["email"]
        h = {"Authorization": f"Bearer {self.key(cfg)}", "Content-Type": "application/x-www-form-urlencoded", "Idempotency-Key": a.reference}
        code, data = _http("POST", self.base() + "/v1/checkout/sessions", h, form=form)
        if code == 200 and data.get("url"):
            return Initiated("PENDING", str(data.get("id") or ""), "", str(data["url"]))
        err = (data.get("error") or {}) if isinstance(data, dict) else {}
        if code in (401, 403):
            raise GatewayError("Stripe rejected the secret key. Check it under Online payments > Setup.", permanent=True)
        if 400 <= code < 500 and code != 429:
            raise GatewayError(str(err.get("message") or f"Stripe refused the request (HTTP {code}).")[:280], permanent=True)
        raise GatewayError(f"Stripe is unavailable (HTTP {code}).", permanent=False)

    def check(self, a, cfg):
        if not a.provider_ref:
            return Checked("PENDING")
        code, data = _http("GET", f"{self.base()}/v1/checkout/sessions/{a.provider_ref}", {"Authorization": f"Bearer {self.key(cfg)}"})
        if code in (401, 403):
            raise GatewayError("Stripe rejected the secret key.", permanent=True)
        if code == 404:
            return Checked("PENDING", "Stripe does not know this payment page yet.")
        if code != 200:
            raise GatewayError(f"Stripe is unavailable (HTTP {code}).", permanent=False)
        if data.get("payment_status") == "paid":
            if int(data.get("amount_total") or -1) != int(a.charge_amount * 100) or str(data.get("currency", "")).upper() != a.charge_currency:
                return Checked("PENDING", "Amount mismatch: needs manual review.")
            return Checked("SUCCEEDED", "", str(data.get("payment_intent") or data.get("id") or ""))
        if data.get("status") == "expired":
            return Checked("FAILED", "The payment page expired before it was used.")
        return Checked("PENDING")

    def verify_webhook(self, cfg, headers, body, tolerance=300, now=None):
        secret = decrypt(cfg.stripe_webhook_secret_enc)
        if not secret:
            return None
        parts = dict((p.split("=", 1) + [""])[:2] for p in (headers.get("Stripe-Signature") or "").split(",") if "=" in p)
        sigs = [p.split("=", 1)[1] for p in (headers.get("Stripe-Signature") or "").split(",") if p.startswith("v1=")]
        try:
            if not sigs or abs((now or time.time()) - int(parts.get("t", "0"))) > tolerance:
                return False
        except ValueError:
            return False
        expected = hmac.new(secret.encode(), parts["t"].encode() + b"." + body, hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(expected, s) for s in sigs)

    def test_connection(self, cfg):
        code, data = _http("GET", self.base() + "/v1/balance", {"Authorization": f"Bearer {self.key(cfg)}"})
        if code in (401, 403):
            raise GatewayError("Stripe rejected the secret key.", permanent=True)
        if code != 200:
            raise GatewayError(f"Stripe is unavailable (HTTP {code}).", permanent=False)
        return f"Connected to Stripe ({'test mode' if not data.get('livemode') else 'LIVE mode'})."


class PayPalGateway:
    """PayPal Orders v2: create an order, send the parent to PayPal, then CAPTURE it once approved.
    Needs a PayPal business account in a country where PayPal can receive (Zambia accounts are send-only).
    The captured status comes from PayPal itself, never from the browser."""
    name = "PAYPAL"
    SANDBOX, LIVE = "https://api-m.sandbox.paypal.com", "https://api-m.paypal.com"

    def base(self, cfg):
        return os.environ.get("PAYPAL_API_BASE", self.SANDBOX if cfg.paypal_env == "sandbox" else self.LIVE).rstrip("/")

    def creds(self, cfg):
        cid, secret = cfg.paypal_client_id, decrypt(cfg.paypal_secret_enc)
        if not (cid and secret):
            raise GatewayError("PayPal is not set up. The school admin must add the client ID and secret under Online payments > Setup.", permanent=True)
        return cid, secret

    def token(self, cfg, fresh=False):
        cid, secret = self.creds(cfg)
        ck, now = (self.base(cfg), cid, _fp(secret)), time.time()
        with _TOKEN_LOCK:
            t = _TOKENS.get(ck)
            if t and not fresh and t[1] > now + 60:
                return t[0]
        basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        code, data = _http("POST", self.base(cfg) + "/v1/oauth2/token", {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"},
                           form={"grant_type": "client_credentials"})
        if code == 200 and data.get("access_token"):
            with _TOKEN_LOCK:
                _TOKENS[ck] = (data["access_token"], now + int(data.get("expires_in") or 300))
            return data["access_token"]
        if code in (400, 401, 403):
            raise GatewayError("PayPal rejected the client ID or secret. Check them under Online payments > Setup.", permanent=True)
        raise GatewayError(f"PayPal is unavailable (HTTP {code}).", permanent=False)

    def _call(self, cfg, method, path, extra=None, body=None):
        for attempt in (1, 2):
            headers = {"Authorization": f"Bearer {self.token(cfg, fresh=attempt == 2)}", "Content-Type": "application/json"}
            headers.update(extra or {})
            code, data = _http(method, self.base(cfg) + path, headers, body if body is not None else ({} if method == "POST" else None))
            if code == 401 and attempt == 1:
                continue
            return code, data

    def initiate(self, a, cfg, callback_url=None, customer=None, return_url=None):
        if not return_url:
            raise GatewayError("The school's public website address is not set (Online payments > Setup). PayPal needs it to bring parents back.", permanent=True)
        body = {"intent": "CAPTURE",
                "purchase_units": [{"reference_id": "fees", "custom_id": a.reference, "invoice_id": a.reference,
                                    "description": f"School fees {a.invoice.number}"[:120],
                                    "amount": {"currency_code": a.charge_currency, "value": f"{a.charge_amount:.2f}"}}],
                "application_context": {"return_url": return_url, "cancel_url": return_url + "&cancelled=1", "user_action": "PAY_NOW", "brand_name": "School fees"}}
        code, data = self._call(cfg, "POST", "/v2/checkout/orders", {"PayPal-Request-Id": a.reference, "Prefer": "return=representation"}, body)
        if code in (200, 201):
            link = next((l["href"] for l in data.get("links", []) if l.get("rel") in ("payer-action", "approve")), "")
            if data.get("id") and link:
                return Initiated("PENDING", str(data["id"]), "", link)
            raise GatewayError("PayPal did not give a payment page address.", permanent=True)
        if code in (401, 403):
            raise GatewayError("PayPal rejected the credentials.", permanent=True)
        if 400 <= code < 500 and code != 429:
            raise GatewayError(_msg(data, f"PayPal refused the request (HTTP {code}).")[:280], permanent=True)
        raise GatewayError(f"PayPal is unavailable (HTTP {code}).", permanent=False)

    @staticmethod
    def _captured(a, order):
        """The capture, if PayPal says it is COMPLETED and for the amount we asked for."""
        for unit in order.get("purchase_units", []):
            for cap in (unit.get("payments") or {}).get("captures", []):
                if cap.get("status") == "COMPLETED":
                    amt = cap.get("amount") or {}
                    if amt.get("currency_code") != a.charge_currency or abs(float(amt.get("value", "-1")) - float(a.charge_amount)) > 0.001:
                        return None, "Amount mismatch: needs manual review."
                    return cap.get("id") or order.get("id"), ""
        return None, ""

    def check(self, a, cfg):
        if not a.provider_ref:
            return Checked("PENDING")
        code, order = self._call(cfg, "GET", f"/v2/checkout/orders/{a.provider_ref}")
        if code in (401, 403):
            raise GatewayError("PayPal rejected the credentials.", permanent=True)
        if code == 404:
            return Checked("PENDING", "PayPal does not know this order yet.")
        if code != 200:
            raise GatewayError(f"PayPal is unavailable (HTTP {code}).", permanent=False)
        status = order.get("status")
        if status == "APPROVED":  # the parent approved on PayPal: now take the money
            c2, cap = self._call(cfg, "POST", f"/v2/checkout/orders/{a.provider_ref}/capture", {"PayPal-Request-Id": a.reference + "-capture"})
            if c2 in (200, 201):
                order = cap
            elif c2 == 422:  # already captured: read it again
                _, order = self._call(cfg, "GET", f"/v2/checkout/orders/{a.provider_ref}")
            else:
                raise GatewayError(f"PayPal could not capture the payment (HTTP {c2}).", permanent=False)
            status = order.get("status")
        if status == "COMPLETED":
            ref, why = self._captured(a, order)
            return Checked("SUCCEEDED", "", str(ref)) if ref else Checked("PENDING", why or "PayPal has not completed the capture yet.")
        if status == "VOIDED":
            return Checked("FAILED", "The PayPal order was cancelled.")
        return Checked("PENDING")

    def verify_webhook(self, cfg, headers, body):
        return None

    def test_connection(self, cfg):
        self.token(cfg, fresh=True)
        return f"Connected to PayPal ({cfg.paypal_env})."


GATEWAYS = {"SIMULATOR": SimulatorGateway(), "LIPILA": LipilaGateway(), "MTN_MOMO": MtnMomoGateway(), "AIRTEL_MONEY": AirtelMoneyGateway(),
            "STRIPE": StripeGateway(), "PAYPAL": PayPalGateway()}


def select_gateway(cfg, method):
    """Which provider handles this payment method for this school."""
    if cfg.mode == "TEST":
        return GATEWAYS["SIMULATOR"]
    if method == "MTN_MOMO" and cfg.mtn_provider == "MTN_DIRECT":
        return GATEWAYS["MTN_MOMO"]
    if method == "AIRTEL_MONEY" and cfg.airtel_provider == "AIRTEL_DIRECT":
        return GATEWAYS["AIRTEL_MONEY"]
    if method in ("STRIPE", "PAYPAL"):
        return GATEWAYS[method]
    return GATEWAYS.get(cfg.gateway, GATEWAYS["LIPILA"])

import csv
import hmac
import json
import re

from django.db.models import Q
from django.http import HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from accounts.throttles import PayThrottle
from fees.models import Invoice
from portal.views import children_of
from tenancy.context import tenant_context
from tenancy.models import Tenant
from tenancy.secrets import decrypt, encrypt
from tenancy.viewsets import parse_uuid
from notifications.models import new_verify_token

from . import service
from .gateways import GATEWAYS, GatewayError
from .models import PaymentAttempt, PaymentSettings
from .service import METHODS

OFFICE = ("ADMIN", "FINANCE")


def mask(p):
    return p[:5] + "***" + p[-3:] if p and len(p) > 8 else p


def attempt_dict(a, role="ADMIN"):
    st = a.invoice.student
    return {"id": str(a.id), "reference": a.reference, "provider_ref": a.provider_ref, "status": a.status, "method": a.method,
            "amount": float(a.amount), "currency": a.currency, "msisdn": mask(a.msisdn) if role == "HEADMASTER" else a.msisdn,
            "invoice_id": str(a.invoice_id), "invoice_number": a.invoice.number, "student_name": f"{st.first_name} {st.last_name}",
            "admission_no": st.admission_no, "failure_reason": a.failure_reason, "note": a.note, "checkout_url": a.checkout_url,
            "charge_currency": a.charge_currency, "charge_amount": float(a.charge_amount) if a.charge_amount is not None else None,
            "gateway": a.gateway, "test_mode": a.gateway == "SIMULATOR", "payment_recorded": a.payment_id is not None,
            "created_at": a.created_at, "completed_at": a.completed_at, "expires_at": a.expires_at}


def settings_payload(request):
    c = service.get_settings()
    t = Tenant.objects.get(id=request.user.tenant_id)
    path = f"/api/webhooks/payments/{t.slug}/{c.webhook_token}"
    return {"mode": c.mode, "gateway": c.gateway, "lipila_env": c.lipila_env, "has_api_key": bool(c.api_key_enc),
            "has_webhook_secret": bool(c.webhook_secret_enc), "public_base_url": c.public_base_url, "webhook_path": path,
            "callback_url": (c.public_base_url + path) if c.public_base_url else "",
            "enabled": {"mtn": c.enable_mtn, "airtel": c.enable_airtel, "zamtel": c.enable_zamtel, "card": c.enable_card,
                        "stripe": c.enable_stripe, "paypal": c.enable_paypal},
            "min_payment": float(c.min_payment), "allow_partial": c.allow_partial,
            "mtn_provider": c.mtn_provider, "mtn_env": c.mtn_env, "mtn_api_user": c.mtn_api_user,
            "has_mtn_subscription_key": bool(c.mtn_subscription_key_enc), "has_mtn_api_key": bool(c.mtn_api_key_enc),
            "airtel_provider": c.airtel_provider, "airtel_env": c.airtel_env, "airtel_client_id": c.airtel_client_id,
            "has_airtel_client_secret": bool(c.airtel_client_secret_enc),
            "has_stripe_secret_key": bool(c.stripe_secret_key_enc), "has_stripe_webhook_secret": bool(c.stripe_webhook_secret_enc),
            "paypal_env": c.paypal_env, "paypal_client_id": c.paypal_client_id, "has_paypal_secret": bool(c.paypal_secret_enc),
            "intl_currency": c.intl_currency, "intl_rate": float(c.intl_rate)}


class SettingsView(APIView):
    permission_classes = [only("ADMIN")]

    def get(self, request):
        return Response(settings_payload(request))

    def put(self, request):
        c, d = service.get_settings(), request.data
        if "mode" in d:
            if d["mode"] not in PaymentSettings.Mode.values:
                raise ValidationError({"mode": "Choose Off, Test or Live."})
            c.mode = d["mode"]
        if "lipila_env" in d:
            if d["lipila_env"] not in ("SANDBOX", "LIVE"):
                raise ValidationError({"lipila_env": "Choose Sandbox or Live keys."})
            c.lipila_env = d["lipila_env"]
        if "mtn_provider" in d:
            if d["mtn_provider"] not in ("LIPILA", "MTN_DIRECT"):
                raise ValidationError({"mtn_provider": "Choose Lipila or MTN directly."})
            c.mtn_provider = d["mtn_provider"]
        if "mtn_env" in d:
            if d["mtn_env"] not in ("sandbox", "mtnzambia"):
                raise ValidationError({"mtn_env": "Choose Sandbox or Production (MTN Zambia)."})
            c.mtn_env = d["mtn_env"]
        if "mtn_api_user" in d:
            v = str(d["mtn_api_user"] or "").strip()
            if v and not re.match(r"^[0-9a-fA-F-]{32,40}$", v):
                raise ValidationError({"mtn_api_user": "The API user is a long code like 9f92971b-cd2e-4feb-9053-0b14d53ac4f5."})
            c.mtn_api_user = v
        if str(d.get("mtn_subscription_key") or "").strip():
            c.mtn_subscription_key_enc = encrypt(str(d["mtn_subscription_key"]).strip())
        if str(d.get("mtn_api_key") or "").strip():
            c.mtn_api_key_enc = encrypt(str(d["mtn_api_key"]).strip())
        if "airtel_provider" in d:
            if d["airtel_provider"] not in ("LIPILA", "AIRTEL_DIRECT"):
                raise ValidationError({"airtel_provider": "Choose Lipila or Airtel directly."})
            c.airtel_provider = d["airtel_provider"]
        if "airtel_env" in d:
            if d["airtel_env"] not in ("uat", "production"):
                raise ValidationError({"airtel_env": "Choose Testing or Production."})
            c.airtel_env = d["airtel_env"]
        if "airtel_client_id" in d:
            c.airtel_client_id = str(d["airtel_client_id"] or "").strip()[:120]
        if str(d.get("airtel_client_secret") or "").strip():
            c.airtel_client_secret_enc = encrypt(str(d["airtel_client_secret"]).strip())
        if str(d.get("stripe_secret_key") or "").strip():
            k = str(d["stripe_secret_key"]).strip()
            if not (k.startswith("sk_") or k.startswith("rk_")):
                raise ValidationError({"stripe_secret_key": "A Stripe secret key starts with sk_ (or rk_ for a restricted key). Never paste the publishable key (pk_)."})
            c.stripe_secret_key_enc = encrypt(k)
        if str(d.get("stripe_webhook_secret") or "").strip():
            c.stripe_webhook_secret_enc = encrypt(str(d["stripe_webhook_secret"]).strip())
        if "paypal_env" in d:
            if d["paypal_env"] not in ("sandbox", "live"):
                raise ValidationError({"paypal_env": "Choose Sandbox or Live."})
            c.paypal_env = d["paypal_env"]
        if "paypal_client_id" in d:
            c.paypal_client_id = str(d["paypal_client_id"] or "").strip()[:160]
        if str(d.get("paypal_secret") or "").strip():
            c.paypal_secret_enc = encrypt(str(d["paypal_secret"]).strip())
        if "intl_currency" in d:
            if d["intl_currency"] not in ("USD", "EUR", "GBP", "ZAR"):
                raise ValidationError({"intl_currency": "Choose USD, EUR, GBP or ZAR."})
            c.intl_currency = d["intl_currency"]
        if "intl_rate" in d:
            from decimal import Decimal, InvalidOperation
            try:
                v = Decimal(str(d["intl_rate"]))
            except (InvalidOperation, ValueError):
                raise ValidationError({"intl_rate": "Enter how many kwacha one unit of the currency is worth, for example 27.5."})
            if not v.is_finite() or v < 0 or v > 1000000:
                raise ValidationError({"intl_rate": "Enter a sensible exchange rate."})
            c.intl_rate = v.quantize(Decimal("0.0001"))
        if "public_base_url" in d:
            v = str(d["public_base_url"] or "").strip().rstrip("/")
            if v and not re.match(r"^https?://[^\s/]+$", v):
                raise ValidationError({"public_base_url": "Use the website address only, for example https://school.example.com"})
            c.public_base_url = v
        for k, attr in (("mtn", "enable_mtn"), ("airtel", "enable_airtel"), ("zamtel", "enable_zamtel"), ("card", "enable_card"),
                        ("stripe", "enable_stripe"), ("paypal", "enable_paypal")):
            if d.get("enabled") and k in d["enabled"]:
                setattr(c, attr, bool(d["enabled"][k]))
        if "min_payment" in d:
            try:
                v = float(d["min_payment"])
            except (TypeError, ValueError):
                raise ValidationError({"min_payment": "Enter an amount."})
            if v < 0:
                raise ValidationError({"min_payment": "Cannot be negative."})
            c.min_payment = round(v, 2)
        if "allow_partial" in d:
            c.allow_partial = bool(d["allow_partial"])
        if str(d.get("api_key") or "").strip():
            c.api_key_enc = encrypt(str(d["api_key"]).strip())
        if str(d.get("webhook_secret") or "").strip():
            c.webhook_secret_enc = encrypt(str(d["webhook_secret"]).strip())
        if d.get("rotate_webhook_token"):
            c.webhook_token = new_verify_token()
        if c.mode == "LIVE":
            miss = service.missing_credentials(c)
            if miss:
                raise ValidationError({"mode": "Live still needs: " + "; ".join(miss) + ". Use Test until you have them."})
        c.save()
        return Response(settings_payload(request))


class MtnSandboxView(APIView):
    """Sandbox only: create MTN's throw-away API user and key from the subscription key (MTN's own provisioning API)."""
    permission_classes = [only("ADMIN")]

    def post(self, request):
        c = service.get_settings()
        if c.mtn_env != "sandbox":
            raise ValidationError({"detail": "Sandbox API users can only be created for the Sandbox. In production MTN issues the API user and key through its partner portal."})
        sub = decrypt(c.mtn_subscription_key_enc)
        if not sub:
            raise ValidationError({"detail": "Save the subscription key first (the PRIMARY key of the Collections product)."})
        from urllib.parse import urlparse
        host = urlparse(c.public_base_url).hostname or "localhost"
        try:
            user, key = GATEWAYS["MTN_MOMO"].provision_sandbox(c, sub, host)
        except GatewayError as e:
            raise ValidationError({"detail": str(e)})
        c.mtn_api_user, c.mtn_api_key_enc = user, encrypt(key)
        c.save()
        return Response({**settings_payload(request), "message": "Sandbox API user and key created and saved."})


class TestConnectionView(APIView):
    """'Test connection' for any direct provider: asks the provider to accept the saved credentials."""
    permission_classes = [only("ADMIN")]
    GW = {"mtn": "MTN_MOMO", "airtel": "AIRTEL_MONEY", "stripe": "STRIPE", "paypal": "PAYPAL"}

    def post(self, request, provider):
        if provider not in self.GW:
            raise NotFound()
        try:
            return Response({"ok": True, "message": GATEWAYS[self.GW[provider]].test_connection(service.get_settings())})
        except GatewayError as e:
            return Response({"ok": False, "message": str(e)})


class MtnTestView(APIView):
    permission_classes = [only("ADMIN")]

    def post(self, request):
        try:
            return Response({"ok": True, "message": GATEWAYS["MTN_MOMO"].test_connection(service.get_settings())})
        except GatewayError as e:
            return Response({"ok": False, "message": str(e)})


# ---------------- parents ----------------
def own_invoice(request, pk):
    inv = Invoice.objects.select_related("student").filter(id=pk).first()
    if inv is None or not children_of(request.user.id).filter(id=inv.student_id).exists():
        raise NotFound()
    return inv


def own_attempt(request, pk):
    a = PaymentAttempt.objects.select_related("invoice__student").filter(id=pk).first()
    if a is None or not children_of(request.user.id).filter(id=a.invoice.student_id).exists():
        raise NotFound()
    return a


class OptionsView(APIView):
    permission_classes = [only("PARENT")]

    def get(self, request):
        c = service.get_settings()
        return Response({"enabled": c.mode != "OFF", "test_mode": c.mode == "TEST",
                         "mtn_sandbox": c.mode == "LIVE" and c.mtn_provider == "MTN_DIRECT" and c.mtn_env == "sandbox" and c.enable_mtn,
                         "methods": [{"id": m, "label": METHODS[m][0]} for m in service.enabled_methods(c)],
                         "intl": {"currency": c.intl_currency, "rate": float(c.intl_rate)},
                         "min_payment": float(c.min_payment), "allow_partial": c.allow_partial})


class PayView(APIView):
    permission_classes = [only("PARENT")]
    throttle_classes = [PayThrottle]

    def post(self, request, pk):
        inv = own_invoice(request, pk)
        d = request.data
        try:
            a = service.initiate(request.user, inv, d.get("amount"), str(d.get("method") or ""), str(d.get("phone") or ""), str(d.get("email") or ""))
        except service.PendingExists as e:
            return Response({"detail": "A payment for this invoice is already waiting for approval. Approve it on your phone, or wait for it to time out.",
                             "attempt": attempt_dict(e.attempt)}, status=409)
        return Response(attempt_dict(a), status=201)


class AttemptView(APIView):
    """The parent's screen polls this. Each call also asks the provider, so the answer appears within seconds."""
    permission_classes = [only("PARENT")]

    def get(self, request, pk):
        a = own_attempt(request, pk)
        return Response(attempt_dict(service.refresh(a.id)))

    def post(self, request, pk):  # cancel
        a = own_attempt(request, pk)
        if a.status != "PENDING":
            return Response({"detail": "This payment has already finished."}, status=409)
        return Response(attempt_dict(service.cancel(a)))


class SimulateView(APIView):
    """TEST mode only: lets staff and parents finish a simulated payment by hand to rehearse every outcome."""
    permission_classes = [only("ADMIN", "FINANCE", "PARENT")]

    def post(self, request, pk):
        a = own_attempt(request, pk) if request.user.role == "PARENT" else PaymentAttempt.objects.select_related("invoice__student").filter(id=pk).first()
        if a is None:
            raise NotFound()
        if a.gateway != "SIMULATOR" or service.get_settings().mode != "TEST":
            raise PermissionDenied("Simulated results are only available in Test mode.")
        outcome = request.data.get("outcome")
        if outcome not in ("success", "fail"):
            raise ValidationError({"outcome": "Use success or fail."})
        a = service.settle(a.id, "SUCCEEDED" if outcome == "success" else "FAILED", "Declined (simulated)", f"SIM-{a.reference}")
        return Response(attempt_dict(a, request.user.role))


# ---------------- staff ----------------
class ListView(APIView):
    permission_classes = [only("ADMIN", "FINANCE", "HEADMASTER")]

    def get(self, request):
        qs = PaymentAttempt.objects.select_related("invoice__student")
        counts = {}
        for s in qs.values_list("status", flat=True):
            counts[s] = counts.get(s, 0) + 1
        st = request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)
        s = request.query_params.get("search", "").strip()
        if s:
            qs = qs.filter(Q(invoice__student__first_name__icontains=s) | Q(invoice__student__last_name__icontains=s) | Q(reference__icontains=s)
                           | Q(provider_ref__icontains=s) | Q(invoice__number__icontains=s) | Q(msisdn__icontains=s))
        return Response({"counts": counts, "attempts": [attempt_dict(a, request.user.role) for a in qs.order_by("-created_at")[:300]]})


class CheckView(APIView):
    permission_classes = [only(*OFFICE)]

    def post(self, request, pk):
        a = PaymentAttempt.objects.filter(id=pk).first()
        if a is None:
            raise NotFound()
        return Response(attempt_dict(service.refresh(a.id, force=True), request.user.role))


class ExportView(APIView):
    permission_classes = [only(*OFFICE)]

    def get(self, request):
        r = HttpResponse(content_type="text/csv; charset=utf-8")
        r["Content-Disposition"] = 'attachment; filename="online-payments.csv"'
        w = csv.writer(r)
        w.writerow(["Date", "Our reference", "Provider reference", "Student", "Admission no", "Invoice", "Method", "Phone", "Amount", "Currency", "Charged currency", "Charged amount", "Status", "Reason", "Note", "Recorded as payment"])
        for a in PaymentAttempt.objects.select_related("invoice__student").order_by("-created_at"):
            st = a.invoice.student
            w.writerow([a.created_at.strftime("%Y-%m-%d %H:%M"), a.reference, a.provider_ref, f"{st.first_name} {st.last_name}", st.admission_no,
                        a.invoice.number, a.method, a.msisdn, f"{a.amount:.2f}", a.currency, a.charge_currency, f"{a.charge_amount:.2f}" if a.charge_amount is not None else "", a.status, a.failure_reason, a.note, "yes" if a.payment_id else "no"])
        return r


class WebhookView(APIView):
    """The provider's callback. It is only a nudge: we verify the signature when a secret is set, then ASK THE PROVIDER
    for the real status. A callback that claims success while the provider says otherwise records nothing."""
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = []

    def put(self, request, slug, token):
        """MTN's callbacks arrive as unsigned PUTs. They are only a nudge: the real status is fetched from MTN."""
        return self._handle(request, slug, token, signed=False)

    def post(self, request, slug, token):
        return self._handle(request, slug, token, signed=True)

    def _handle(self, request, slug, token, signed):
        t = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
        if t is None:
            raise NotFound()
        raw = request.body
        with tenant_context(t.id):
            cfg = service.get_settings()
            if not hmac.compare_digest(str(token), cfg.webhook_token):
                raise NotFound()
            try:
                body = json.loads(raw)
                obj = (body.get("data") or {}).get("object") or {}          # Stripe events
                ref = str(body.get("referenceId") or body.get("externalId") or (body.get("transaction") or {}).get("id")
                          or obj.get("client_reference_id") or "")
            except (ValueError, AttributeError):
                raise ValidationError({"detail": "Not JSON."})
            a = PaymentAttempt.objects.filter(reference=ref).first() if ref else None
            if a is not None:
                if signed:   # a signature is demanded only from providers that sign (Lipila, Stripe)
                    verdict = GATEWAYS[a.gateway].verify_webhook(cfg, request.headers, raw)
                    if verdict is False:
                        raise PermissionDenied("Bad signature.")
                service.refresh(a.id, force=True)
        return Response({"ok": True})

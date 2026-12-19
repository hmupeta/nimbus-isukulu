import hmac
import json
import re
import uuid
from hashlib import sha256

from django.db.models import Q
from django.http import HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from fees.models import Invoice
from fees.services import annotate_paid
from students.models import Term
from tenancy.context import tenant_context
from tenancy.models import Tenant
from tenancy.secrets import decrypt, encrypt
from tenancy.viewsets import get_param, parse_uuid

from . import service
from .models import Notification, WhatsAppSettings, new_verify_token
from .phone import to_whatsapp_number

TPL_NAME = re.compile(r"^[a-z0-9_]{1,100}$")
FLAGS = {"results": "tpl_results", "invoice": "tpl_invoice", "payment": "tpl_payment", "reminder": "tpl_reminder"}


def settings_payload(request):
    c = service.get_settings()
    t = Tenant.objects.get(id=request.user.tenant_id)
    return {"mode": c.mode, "phone_number_id": c.phone_number_id, "has_access_token": bool(c.access_token_enc),
            "has_app_secret": bool(c.app_secret_enc), "verify_token": c.verify_token,
            "webhook_path": f"/api/webhooks/whatsapp/{t.slug}", "default_country_code": c.default_country_code, "language": c.language,
            "templates": {k: getattr(c, v) for k, v in FLAGS.items()},
            "enabled": {k: getattr(c, "send_" + k) for k in FLAGS}}


class SettingsView(APIView):
    permission_classes = [only("ADMIN")]

    def get(self, request):
        return Response(settings_payload(request))

    def put(self, request):
        c, d = service.get_settings(), request.data
        if "mode" in d:
            if d["mode"] not in WhatsAppSettings.Mode.values:
                raise ValidationError({"mode": "Choose Off, Test or Live."})
            c.mode = d["mode"]
        if "phone_number_id" in d:
            v = str(d["phone_number_id"] or "").strip()
            if v and not v.isdigit():
                raise ValidationError({"phone_number_id": "The phone number ID is a number from the Meta dashboard (digits only)."})
            c.phone_number_id = v
        if "default_country_code" in d:
            v = str(d["default_country_code"] or "").strip()
            if not v.isdigit() or not 1 <= len(v) <= 4:
                raise ValidationError({"default_country_code": "Digits only, for example 260."})
            c.default_country_code = v
        if "language" in d:
            v = str(d["language"] or "").strip()
            if not re.match(r"^[a-z]{2}(_[A-Z]{2})?$", v):
                raise ValidationError({"language": "Use a code such as en or en_GB."})
            c.language = v
        for k, attr in FLAGS.items():
            if d.get("templates") and k in d["templates"]:
                v = str(d["templates"][k] or "").strip()
                if not TPL_NAME.match(v):
                    raise ValidationError({"templates": "Template names use lowercase letters, numbers and underscores only."})
                setattr(c, attr, v)
            if d.get("enabled") and k in d["enabled"]:
                setattr(c, "send_" + k, bool(d["enabled"][k]))
        if str(d.get("access_token") or "").strip():
            c.access_token_enc = encrypt(str(d["access_token"]).strip())
        if str(d.get("app_secret") or "").strip():
            c.app_secret_enc = encrypt(str(d["app_secret"]).strip())
        if d.get("rotate_verify_token"):
            c.verify_token = new_verify_token()
        if c.mode == "LIVE" and not (c.phone_number_id and c.access_token_enc):
            raise ValidationError({"mode": "Live needs the phone number ID and access token first. Use Test until you have them."})
        c.save()
        return Response(settings_payload(request))


class TemplatesView(APIView):
    permission_classes = [only("ADMIN")]

    def get(self, request):
        c = service.get_settings()
        return Response([{"kind": k, "label": v["label"], "name": getattr(c, "tpl_" + v["flag"]), "language": c.language,
                          "variables": v["variables"], "text": v["text"]} for k, v in service.TEMPLATES.items()])


def row(n):
    g, s = n.guardian, n.student
    return {"id": str(n.id), "kind": n.kind, "status": n.status, "guardian_name": service.person(g) if g else "(test number)",
            "student_name": f"{s.first_name} {s.last_name}" if s else "", "to_phone": n.to_phone, "template_name": n.template_name,
            "preview": n.preview, "error": n.error, "attempts": n.attempts, "created_at": n.created_at, "sent_at": n.sent_at}


class MessagesView(APIView):
    permission_classes = [only("ADMIN", "HEADMASTER", "FINANCE")]

    def get(self, request):
        qs = Notification.objects.select_related("guardian", "student")
        counts = {}
        for st in qs.values_list("status", flat=True):
            counts[st] = counts.get(st, 0) + 1
        status = request.query_params.get("status")
        if status:
            qs = qs.filter(status=status)
        s = request.query_params.get("search", "").strip()
        if s:
            qs = qs.filter(Q(guardian__first_name__icontains=s) | Q(guardian__last_name__icontains=s) | Q(student__first_name__icontains=s)
                           | Q(student__last_name__icontains=s) | Q(to_phone__icontains=s) | Q(preview__icontains=s))
        return Response({"counts": counts, "messages": [row(n) for n in qs.order_by("-created_at")[:300]]})


class RetryView(APIView):
    permission_classes = [only("ADMIN", "FINANCE")]

    def post(self, request, pk):
        n = Notification.objects.filter(id=pk).first()
        if n is None:
            raise NotFound()
        if n.status != "FAILED":
            return Response({"detail": "Only failed messages can be retried."}, status=409)
        n.status, n.attempts, n.error, n.next_attempt_at = "QUEUED", 0, "", None
        n.save()
        return Response(row(n))


class TestSendView(APIView):
    permission_classes = [only("ADMIN")]

    def post(self, request):
        c = service.get_settings()
        if c.mode == "OFF":
            raise ValidationError({"detail": "Turn WhatsApp on (Test or Live) first."})
        to = to_whatsapp_number(str(request.data.get("phone") or ""), c.default_country_code)
        if to is None:
            raise ValidationError({"phone": "That does not look like a valid phone number."})
        n, _ = service.enqueue("TEST", None, None, service.TEST_PARAMS, f"test:{uuid.uuid4()}", to_override=to)
        return Response(row(n), status=201)


class RemindersView(APIView):
    """Queue a fee reminder for every unpaid invoice of a term (at most one per invoice per week)."""
    permission_classes = [only("ADMIN", "FINANCE")]

    def post(self, request):
        c = service.get_settings()
        if c.mode == "OFF":
            raise ValidationError({"detail": "Turn WhatsApp on (Test or Live) first, under WhatsApp > Setup."})
        if not c.send_reminder:
            raise ValidationError({"detail": "Fee reminders are switched off under WhatsApp > Setup."})
        term = Term.objects.filter(id=parse_uuid(request.data.get("term_id"), "termId")).first()
        if term is None:
            raise NotFound("Term not found.")
        import datetime
        invs = [i for i in annotate_paid(Invoice.objects.filter(term=term).select_related("student")) if i.paid < i.total]
        if request.data.get("overdue_only"):
            invs = [i for i in invs if i.due_date and i.due_date < datetime.date.today()]
        cur, wk = service.school_currency(), service.week_key()
        queued = skipped = duplicates = 0
        for i in invs:
            for n, created in service.queue_fee_reminder(i, i.total - i.paid, cur, wk):
                if not created:
                    duplicates += 1
                elif n.status == "SKIPPED":
                    skipped += 1
                else:
                    queued += 1
        return Response({"invoices_considered": len(invs), "queued": queued, "skipped": skipped, "already_sent_this_week": duplicates})


# ---------- delivery receipts from Meta (no login: the signature proves who is calling) ----------
ORDER = {"QUEUED": 0, "SENT": 1, "DELIVERED": 2, "READ": 3}
META = {"delivered": "DELIVERED", "read": "READ", "failed": "FAILED"}


class WebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = []  # we read the raw body ourselves: the signature is computed over the exact bytes

    def _tenant(self, slug):
        t = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
        if t is None:
            raise NotFound()
        return t

    def get(self, request, slug):
        """Meta calls this once, when you press 'Verify and save' in its dashboard."""
        t = self._tenant(slug)
        with tenant_context(t.id):
            ok = hmac.compare_digest(str(request.query_params.get("hub.verify_token", "")), service.get_settings().verify_token)
        if request.query_params.get("hub.mode") != "subscribe" or not ok:
            raise PermissionDenied("Verification failed.")
        return HttpResponse(request.query_params.get("hub.challenge", ""), content_type="text/plain")

    def post(self, request, slug):
        t = self._tenant(slug)
        raw = request.body
        with tenant_context(t.id):
            secret = decrypt(service.get_settings().app_secret_enc)
            if not secret:
                raise PermissionDenied("The app secret is not set for this school.")
            expected = "sha256=" + hmac.new(secret.encode(), raw, sha256).hexdigest()
            if not hmac.compare_digest(expected, request.headers.get("X-Hub-Signature-256", "")):
                raise PermissionDenied("Bad signature.")
            try:
                payload = json.loads(raw)
            except ValueError:
                raise ValidationError({"detail": "Not JSON."})
            updated = 0
            for entry in payload.get("entry", []):
                for change in entry.get("changes", []):
                    for st in change.get("value", {}).get("statuses", []):
                        new = META.get(st.get("status"))
                        n = Notification.objects.filter(provider_message_id=st.get("id", "")).first() if new else None
                        if n is None:
                            continue
                        if new == "FAILED":
                            err = (st.get("errors") or [{}])[0]
                            n.status, n.error = "FAILED", f"{err.get('code', '')}: {err.get('title') or err.get('message', 'delivery failed')}"[:290]
                        elif ORDER.get(new, 0) > ORDER.get(n.status, 0):
                            n.status = new
                        else:
                            continue
                        n.save()
                        updated += 1
        return Response({"ok": True, "updated": updated})

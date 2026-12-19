import datetime
import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from tenancy.secrets import decrypt

from . import whatsapp
from .models import Notification
from .service import get_settings

log = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


def process_school(limit=50):
    """Send what is due for the school currently in context. Returns counts."""
    cfg = get_settings()
    counts = {"sent": 0, "failed": 0, "retry": 0}
    if cfg.mode == "OFF":
        return counts
    now = timezone.now()
    ids = list(Notification.objects.filter(status="QUEUED").filter(Q(next_attempt_at__isnull=True) | Q(next_attempt_at__lte=now))
               .order_by("created_at").values_list("id", flat=True)[:limit])
    for nid in ids:
        with transaction.atomic():
            n = Notification.objects.select_for_update(skip_locked=True).filter(id=nid, status="QUEUED").first()
            if n is None:
                continue
            if cfg.mode == "TEST":
                n.status, n.provider_message_id, n.sent_at = "SENT", f"test-{n.id}", now
                counts["sent"] += 1
            elif not cfg.phone_number_id or not cfg.access_token_enc:
                n.status, n.error = "FAILED", "WhatsApp is not fully set up: add the phone number ID and access token."
                counts["failed"] += 1
            else:
                try:
                    n.provider_message_id = whatsapp.send_template(cfg.phone_number_id, decrypt(cfg.access_token_enc), n.to_phone,
                                                                   n.template_name, n.language, n.params)
                    n.status, n.sent_at, n.error = "SENT", now, ""
                    counts["sent"] += 1
                except whatsapp.ProviderError as e:
                    n.attempts += 1
                    n.error = str(e)
                    if e.permanent or n.attempts >= MAX_ATTEMPTS:
                        n.status = "FAILED"
                        counts["failed"] += 1
                    else:
                        n.next_attempt_at = now + datetime.timedelta(minutes=2 ** n.attempts)
                        counts["retry"] += 1
            n.save()
    return counts

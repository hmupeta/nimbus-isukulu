import time

from django.core.management.base import BaseCommand

from notifications.worker import process_school
from billing.online import reconcile_school as reconcile_billing
from payments.service import reconcile_school
from tenancy.context import tenant_context
from tenancy.models import Tenant


class Command(BaseCommand):
    help = "Background worker for every school: sends queued WhatsApp messages and finishes online payments. Keep it running (one extra window), or run it with --once from a scheduler."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Process what is due now, then exit.")
        parser.add_argument("--interval", type=int, default=15, help="Seconds between checks (default 15).")

    def handle(self, *args, **o):
        self.stdout.write("Message sender running. Press Ctrl+C to stop." if not o["once"] else "Processing queued messages once.")
        try:
            while True:
                for t in Tenant.objects.filter(status="ACTIVE"):
                    with tenant_context(t.id):
                        c = process_school()
                        p = reconcile_school()
                        reconcile_billing()
                    if any(c.values()):
                        self.stdout.write(f"{t.slug}: messages sent {c['sent']}, failed {c['failed']}, will retry {c['retry']}")
                    if any(p.values()):
                        self.stdout.write(f"{t.slug}: payments confirmed {p['settled']}, failed {p['failed']}, timed out {p['expired']}")
                if o["once"]:
                    return
                time.sleep(o["interval"])
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")

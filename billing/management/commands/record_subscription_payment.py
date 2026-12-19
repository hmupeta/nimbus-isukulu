from django.core.management.base import BaseCommand, CommandError

from billing import service
from tenancy.context import tenant_context
from tenancy.models import Tenant


class Command(BaseCommand):
    help = "PLATFORM ADMIN: record money received from a school, AFTER checking the mobile money or bank statement."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True)
        parser.add_argument("--invoice", required=True, help="The SUB-… number the school quoted")
        parser.add_argument("--amount", required=True)
        parser.add_argument("--method", choices=["MOMO", "BANK", "CARD", "CASH"], required=True)
        parser.add_argument("--reference", required=True, help="The MTN/bank transaction reference, exactly as on the statement")

    def handle(self, *args, **o):
        t = Tenant.objects.using("owner").filter(slug=o["slug"]).first()
        if t is None:
            raise CommandError(f"No school called {o['slug']}.")
        try:
            with tenant_context(t.id, using="owner"):
                inv, sub = service.record_payment(o["invoice"], o["amount"], o["method"], o["reference"], using="owner")
        except Exception as e:  # noqa: BLE001 - show the reason plainly to the platform admin
            raise CommandError(str(e))
        self.stdout.write(self.style.SUCCESS(
            f"Recorded {inv.number} as paid. {t.slug} is now ACTIVE until {sub.paid_through}."
            if inv.kind == "TERM" else f"Recorded setup fee {inv.number} as paid."))

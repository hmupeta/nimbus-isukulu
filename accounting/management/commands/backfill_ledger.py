from django.core.management.base import BaseCommand, CommandError

from accounting import services
from fees.models import Invoice, Payment
from tenancy.context import tenant_context
from tenancy.models import Tenant


class Command(BaseCommand):
    help = "PLATFORM ADMIN: post invoices and payments created BEFORE the ledger existed. Safe to run again: nothing is posted twice."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True)

    def handle(self, *args, **o):
        t = Tenant.objects.using("owner").filter(slug=o["slug"]).first()
        if t is None:
            raise CommandError(f"No school called {o['slug']}.")
        # posting writes through the app connection (row-level security applies), so run it there
        with tenant_context(t.id):
            inv_n = pay_n = 0
            for inv in Invoice.objects.order_by("issued_on", "number"):
                if services.post_invoice(inv) is not None:
                    inv_n += 1
            for p in Payment.objects.order_by("received_on", "created_at"):
                if services.post_payment(p) is not None:
                    pay_n += 1
                if p.is_void and services.reverse_payment(p) is not None:
                    pay_n += 1
        self.stdout.write(self.style.SUCCESS(f"{t.slug}: posted {inv_n} invoice(s) and {pay_n} payment entr(ies)."))

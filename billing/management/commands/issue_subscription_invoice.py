from django.core.management.base import BaseCommand, CommandError

from billing import service
from tenancy.context import tenant_context
from tenancy.models import Tenant


class Command(BaseCommand):
    help = "PLATFORM ADMIN: bill a school for its setup fee or a term. Price follows the school's active pupil count."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True)
        parser.add_argument("--kind", choices=["SETUP", "TERM"], required=True)
        parser.add_argument("--label", default="", help='For example "Term 1 2027"')

    def handle(self, *args, **o):
        t = Tenant.objects.using("owner").filter(slug=o["slug"]).first()
        if t is None:
            raise CommandError(f"No school called {o['slug']}.")
        with tenant_context(t.id, using="owner"):
            inv = service.issue_invoice(o["kind"], o["label"] or o["kind"].title(), using="owner")
        self.stdout.write(self.style.SUCCESS(
            f"Issued {inv.number} to {t.slug}: {inv.band}, {inv.pupil_count} pupils, amount {inv.amount} (kwacha)."))

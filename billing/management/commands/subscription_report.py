from django.core.management.base import BaseCommand

from billing import service
from tenancy.context import tenant_context
from tenancy.models import Tenant


class Command(BaseCommand):
    help = "PLATFORM ADMIN: every school's subscription state, pupils, what is owed and when access ends."

    def handle(self, *args, **o):
        self.stdout.write(f"{'school':<18}{'state':<11}{'pupils':>7}  {'band':<9}{'open bills':>11}  paid through")
        for t in Tenant.objects.using("owner").order_by("slug"):
            with tenant_context(t.id, using="owner"):
                from billing.models import SubscriptionInvoice
                from students.models import Student
                sub = service.get_sub(using="owner")
                pupils = Student.objects.using("owner").filter(status="ACTIVE").count()
                band, _ = service.band_for(pupils)
                owed = SubscriptionInvoice.objects.using("owner").filter(status="OPEN").count()
                self.stdout.write(f"{t.slug:<18}{service.state(sub):<11}{pupils:>7}  {band:<9}{owed:>11}  {sub.paid_through or 'trial ends ' + str(sub.trial_ends)}")

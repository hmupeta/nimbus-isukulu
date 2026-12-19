from django.core.management.base import BaseCommand

from tenancy.provisioning import create_school


class Command(BaseCommand):
    help = "Create a school (tenant) and its first admin user."

    def add_arguments(self, parser):
        parser.add_argument("--slug", required=True, help="School code used at login, e.g. st-marys")
        parser.add_argument("--name", required=True)
        parser.add_argument("--admin-email", required=True)
        parser.add_argument("--admin-password", required=True)

    def handle(self, *args, **o):
        t = create_school(o["slug"], o["name"], o["admin_email"], o["admin_password"])
        self.stdout.write(self.style.SUCCESS(f"School ready: {t.slug} ({t.name})"))

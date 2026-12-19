import sys

from django.core.management.base import BaseCommand
from django.db import connection

SQL = """
SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
       EXISTS (SELECT 1 FROM pg_policy p WHERE p.polrelid = c.oid)
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN information_schema.columns col
  ON col.table_schema = n.nspname AND col.table_name = c.relname AND col.column_name = 'tenant_id'
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY c.relname
"""


class Command(BaseCommand):
    help = "Verify every table with a tenant_id column has forced row-level security and a policy."

    def handle(self, *args, **options):
        with connection.cursor() as cur:
            cur.execute(SQL)
            rows = cur.fetchall()
        bad = 0
        for name, enabled, forced, has_policy in rows:
            ok = enabled and forced and has_policy
            bad += 0 if ok else 1
            self.stdout.write(f"{'OK     ' if ok else 'MISSING'} {name}")
        if not rows:
            self.stdout.write(self.style.ERROR("No tenant tables found - did you run migrate --database=owner?"))
            sys.exit(1)
        if bad:
            self.stdout.write(self.style.ERROR(f"{bad} table(s) lack row-level security. Add enable_rls() in a migration."))
            sys.exit(1)
        self.stdout.write(self.style.SUCCESS(f"All {len(rows)} tenant tables are protected."))

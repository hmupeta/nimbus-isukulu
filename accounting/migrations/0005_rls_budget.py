from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("accounting", "0004_budget"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("accounting_budget")]

from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("payroll", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("payroll_statutorytable"), enable_rls("payroll_staffmember")]

from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("payroll", "0003_payrollrun_payslip_and_more"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("payroll_payrollrun"), enable_rls("payroll_payslip")]

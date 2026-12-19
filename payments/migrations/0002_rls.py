from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("payments", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("payments_paymentsettings"), enable_rls("payments_paymentattempt")]

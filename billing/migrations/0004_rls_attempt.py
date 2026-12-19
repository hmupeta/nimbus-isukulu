from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("billing", "0003_alter_subscriptionpayment_method_subscriptionattempt"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("billing_subscriptionattempt")]

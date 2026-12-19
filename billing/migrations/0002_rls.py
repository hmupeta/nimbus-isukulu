from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("billing_schoolsubscription"), enable_rls("billing_subscriptioninvoice"), enable_rls("billing_subscriptionpayment")]

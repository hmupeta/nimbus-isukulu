from django.db import migrations

from tenancy.rls import enable_rls

TABLES = ["fees_feeitem", "fees_invoice", "fees_invoiceline", "fees_payment"]


class Migration(migrations.Migration):
    dependencies = [("fees", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in TABLES]

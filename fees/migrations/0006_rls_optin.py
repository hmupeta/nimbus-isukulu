from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("fees", "0005_feeitem_kind_invoiceline_kind_feeoptin"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("fees_feeoptin")]

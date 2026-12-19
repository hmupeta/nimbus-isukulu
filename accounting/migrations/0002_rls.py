from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    """Journal lines and entries are APPEND-ONLY for the app role: it can read and insert, never update or delete."""
    dependencies = [("accounting", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [
        enable_rls("accounting_account"),
        enable_rls("accounting_journalentry", grants="SELECT, INSERT"),
        enable_rls("accounting_journalline", grants="SELECT, INSERT"),
    ]

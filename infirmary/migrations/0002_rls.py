from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("infirmary", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("infirmary_entry"), enable_rls("infirmary_note")]

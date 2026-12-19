from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("accommodation", "0005_rolls_exeats"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in ["accommodation_rollcall", "accommodation_rollmark", "accommodation_rollchange", "accommodation_exeat"]]

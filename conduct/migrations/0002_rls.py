from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("conduct", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("conduct_offencetype"), enable_rls("conduct_offence")]

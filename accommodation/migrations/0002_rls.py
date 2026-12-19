from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("accommodation", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in ["accommodation_residence", "accommodation_room", "accommodation_bed", "accommodation_allocation"]]

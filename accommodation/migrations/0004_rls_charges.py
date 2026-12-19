from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("accommodation", "0003_residence_fee_per_period_accommodationcharge"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("accommodation_accommodationcharge")]

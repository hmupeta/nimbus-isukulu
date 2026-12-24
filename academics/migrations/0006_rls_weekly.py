from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("academics", "0005_assessmentsettings_weekconfirmation"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("academics_assessmentsettings"), enable_rls("academics_weekconfirmation")]

from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("academics", "0003_classassignment_assignmentscore"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("academics_classassignment"), enable_rls("academics_assignmentscore")]

from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("leave", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("leave_leavetype"), enable_rls("leave_leaverequest")]

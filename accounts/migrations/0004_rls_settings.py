from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_alter_user_role_schoolsettings"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("accounts_schoolsettings")]

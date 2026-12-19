from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("notifications_whatsappsettings"), enable_rls("notifications_notification")]

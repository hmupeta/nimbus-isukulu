from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("announcements", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("announcements_announcement"), enable_rls("announcements_announcementrecipient")]

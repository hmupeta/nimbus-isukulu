from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("schoolsite", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in ["schoolsite_sitesettings", "schoolsite_heroslide", "schoolsite_newspost", "schoolsite_galleryimage", "schoolsite_schoolevent"]]

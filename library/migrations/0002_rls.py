from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("library", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in ["library_librarysettings", "library_book", "library_loan", "library_reservation"]]

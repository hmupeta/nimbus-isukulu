from django.db import migrations

from tenancy.rls import enable_rls

TABLES = ["academics_subject", "academics_classsubjectteacher", "academics_gradescale",
          "academics_subjectresult", "academics_resultaudit"]


class Migration(migrations.Migration):
    dependencies = [("academics", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in TABLES]

from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("lms", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in ["lms_course", "lms_lesson", "lms_quiz", "lms_question", "lms_attempt", "lms_lessondone"]]

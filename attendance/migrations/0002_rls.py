from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("attendance", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("attendance_classsession"), enable_rls("attendance_sessionmark"), enable_rls("attendance_markchange"), enable_rls("attendance_staffattendance")]

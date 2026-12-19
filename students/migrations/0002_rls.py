from django.db import migrations

from tenancy.rls import enable_rls

TABLES = [
    "students_academicyear", "students_term", "students_gradelevel", "students_schoolclass",
    "students_guardian", "students_student", "students_studentguardian", "students_attendancerecord",
]


class Migration(migrations.Migration):
    dependencies = [("students", "0001_initial"), ("tenancy", "0002_rls_support"), ("accounts", "0002_rls")]

    operations = [enable_rls(t) for t in TABLES]

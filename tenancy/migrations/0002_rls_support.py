from django.db import migrations

CREATE_FN = """
CREATE OR REPLACE FUNCTION current_tenant_id() RETURNS uuid
LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.tenant_id', true), '')::uuid $$
"""


class Migration(migrations.Migration):
    dependencies = [("tenancy", "0001_initial")]

    operations = [
        migrations.RunSQL(CREATE_FN, reverse_sql="DROP FUNCTION IF EXISTS current_tenant_id()"),
        # tenancy_tenant has no RLS: the app only reads it, to find a school by its code.
        migrations.RunSQL("GRANT SELECT ON tenancy_tenant TO school_app", reverse_sql="REVOKE ALL ON tenancy_tenant FROM school_app"),
        # lets `runserver` check for unapplied migrations while connected as school_app
        migrations.RunSQL("GRANT SELECT ON django_migrations TO school_app", reverse_sql=migrations.RunSQL.noop),
    ]

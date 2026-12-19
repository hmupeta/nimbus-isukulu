from django.db import migrations


def enable_rls(table, grants="SELECT, INSERT, UPDATE, DELETE"):
    """Use in a migration for every table that has a tenant_id column."""
    return migrations.RunSQL(
        sql=[
            f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY',
            f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY',
            f'CREATE POLICY tenant_isolation ON "{table}" '
            f"USING (tenant_id = current_tenant_id()) WITH CHECK (tenant_id = current_tenant_id())",
            f'GRANT {grants} ON "{table}" TO school_app',
        ],
        reverse_sql=[
            f'REVOKE ALL ON "{table}" FROM school_app',
            f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"',
            f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY',
            f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY',
        ],
    )

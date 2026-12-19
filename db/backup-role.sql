-- Run ONCE as the postgres admin, connected to the schoolerp database:
--   psql -U postgres -d schoolerp -f db/backup-role.sql
-- Why a special role? The tables use row-level security and even their owner is subject to it, so a normal
-- pg_dump would be refused or come back EMPTY. This role may read every row, but can change nothing.
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'school_backup') THEN
    CREATE ROLE school_backup LOGIN PASSWORD 'backup_pw' NOSUPERUSER BYPASSRLS NOCREATEDB NOCREATEROLE;
  END IF;
END $$;
GRANT CONNECT ON DATABASE schoolerp TO school_backup;
GRANT USAGE ON SCHEMA public TO school_backup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO school_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO school_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE school_owner IN SCHEMA public GRANT SELECT ON TABLES TO school_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE school_owner IN SCHEMA public GRANT SELECT ON SEQUENCES TO school_backup;

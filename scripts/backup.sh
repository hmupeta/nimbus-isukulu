#!/usr/bin/env bash
# Nightly backup for a Linux server. Needs db/backup-role.sql to have been applied once.
set -euo pipefail
OUT_DIR="${BACKUP_DIR:-./backups}"; KEEP_DAYS="${KEEP_DAYS:-30}"
export PGPASSWORD="${BACKUP_DB_PASSWORD:-backup_pw}"
mkdir -p "$OUT_DIR"
FILE="$OUT_DIR/schoolerp-$(date +%Y%m%d-%H%M%S).dump"
pg_dump -h "${DB_HOST:-localhost}" -p "${DB_PORT:-5432}" -U "${BACKUP_DB_USER:-school_backup}" -F c -f "$FILE" "${DB_NAME:-schoolerp}"
pg_restore --list "$FILE" > /dev/null          # proves the file is readable
find "$OUT_DIR" -name 'schoolerp-*.dump' -mtime +"$KEEP_DAYS" -delete
echo "Backup written: $FILE ($(du -h "$FILE" | cut -f1))"

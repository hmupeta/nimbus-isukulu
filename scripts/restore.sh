#!/usr/bin/env bash
# Restore a backup into a NEW database (never over the live one). Run as a Postgres admin.
#   ./restore.sh backups/schoolerp-20261201-220000.dump schoolerp_restored
# Then start the app against it with DB_NAME=schoolerp_restored, check, and swap names when happy.
set -euo pipefail
FILE="$1"; NEWDB="$2"; ADMIN="${PG_ADMIN_USER:-postgres}"; H="${DB_HOST:-localhost}"; P="${DB_PORT:-5432}"
createdb -h "$H" -p "$P" -U "$ADMIN" -O school_owner "$NEWDB"
pg_restore -h "$H" -p "$P" -U "$ADMIN" -d "$NEWDB" --no-owner --role=school_owner "$FILE"
echo "Restored into database: $NEWDB"

# Restore a backup into a NEW database (never over the live one). Asks for the postgres admin password.
#   .\scripts\restore.ps1 -File .\backups\schoolerp-20261201-220000.dump -NewDb schoolerp_restored
param([Parameter(Mandatory=$true)][string]$File, [Parameter(Mandatory=$true)][string]$NewDb,
      [string]$PgBin = "C:\Program Files\PostgreSQL\16\bin", [string]$DbHost = "localhost", [string]$DbPort = "5432")
$ErrorActionPreference = "Stop"
& "$PgBin\createdb.exe" -h $DbHost -p $DbPort -U postgres -O school_owner $NewDb
& "$PgBin\pg_restore.exe" -h $DbHost -p $DbPort -U postgres -d $NewDb --no-owner --role=school_owner $File
if ($LASTEXITCODE -ne 0) { throw "restore reported errors" }
"Restored into database: $NewDb. Start the app with `$env:DB_NAME = '$NewDb'` to check it."

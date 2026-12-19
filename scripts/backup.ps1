# Windows backup. Run once by hand first, then schedule it (see README "Backups").
# Needs db\backup-role.sql applied once. Set BACKUP_DB_PASSWORD if you changed the role's password.
param(
  [string]$PgBin = "C:\Program Files\PostgreSQL\16\bin",
  [string]$OutDir = ".\backups",
  [int]$KeepDays = 30,
  [string]$DbHost = "localhost", [string]$DbPort = "5432", [string]$DbName = "schoolerp"
)
$ErrorActionPreference = "Stop"
$env:PGPASSWORD = if ($env:BACKUP_DB_PASSWORD) { $env:BACKUP_DB_PASSWORD } else { "backup_pw" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$file = Join-Path $OutDir ("schoolerp-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".dump")
& "$PgBin\pg_dump.exe" -h $DbHost -p $DbPort -U school_backup -F c -f $file $DbName
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
& "$PgBin\pg_restore.exe" --list $file | Out-Null      # proves the file is readable
if ($LASTEXITCODE -ne 0) { throw "the backup file could not be read back" }
Get-ChildItem $OutDir -Filter "schoolerp-*.dump" | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$KeepDays) } | Remove-Item
"Backup written: $file ({0:N1} MB)" -f ((Get-Item $file).Length / 1MB)

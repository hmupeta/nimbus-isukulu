# Putting Nimbus iSukulu on a real server (Ubuntu 22.04 / 24.04)

Everything here was tested on Ubuntu with PostgreSQL 16 and gunicorn, except the Caddy and systemd files
(standard templates, not run by us). Do a rehearsal on a throwaway server first.

## 0. What you need
- A server (2 CPU / 2 GB RAM is plenty for one school), a domain name pointing at it, SSH access.
- About an hour the first time.

## 1. Install the software
    sudo apt update && sudo apt install -y postgresql python3-venv python3-pip git caddy rsync
    sudo useradd -r -m -d /srv/school-erp -s /bin/bash schoolerp

## 2. Copy the project and install it
    sudo -u schoolerp -i
    cd /srv/school-erp            # copy/unzip the project files here
    python3 -m venv .venv && .venv/bin/pip install -r requirements-prod.txt

## 3. Database: roles first (edit the three passwords inside the SQL files before running!)
    sudo -u postgres psql -f db/admin-setup-existing-postgres.sql
    sudo -u postgres psql -d schoolerp -f db/backup-role.sql
Use long random passwords. They must match the ones you put in the environment file next.

## 4. Settings
    sudo cp deploy/env.example /etc/school-erp.env && sudo chmod 600 /etc/school-erp.env
    sudo nano /etc/school-erp.env      # fill in every "change-me"
The app REFUSES TO START in production mode if secrets or database passwords are still the development defaults.

## 5. Create tables, then your first school
    set -a; . /etc/school-erp.env; set +a
    .venv/bin/python manage.py migrate --database=owner
    .venv/bin/python manage.py check_rls
    .venv/bin/python manage.py create_school --slug your-school --name "Your School" --admin-email you@example.com --admin-password "a-long-temporary-password"
Do NOT run seed_demo on a real server.

## 6. Start the app and HTTPS
    sudo cp deploy/school-erp.service /etc/systemd/system/ && sudo systemctl enable --now school-erp
    sudo cp deploy/Caddyfile /etc/caddy/Caddyfile      # edit the domain name first
    sudo systemctl reload caddy
Open https://your-domain. Log in with school code `your-school`, then change the password.

## 6b. Background worker (WhatsApp messages and online payments)
    sudo cp deploy/school-erp-worker.service /etc/systemd/system/ && sudo systemctl enable --now school-erp-worker
It sends queued messages and confirms online payments every 15 seconds. WhatsApp: docs/WHATSAPP_SETUP.md. Online payments: docs/ONLINE_PAYMENTS.md. Run it whenever either is in use.
For instant payment confirmations, set "public website address" in Online payments > Setup to your https address (step 6).
Delivery receipts need the public https address from step 6. `SECRETS_KEY` in /etc/school-erp.env must be backed up.

## 7. Backups (do not skip)
    sudo -u schoolerp crontab deploy/crontab.example     # edit the paths and the off-server copy line first
Test it now:  `BACKUP_DIR=/tmp/bk ./scripts/backup.sh`.
**A backup you have never restored is only a hope.** Practise once:
    sudo -u postgres ./scripts/restore.sh /tmp/bk/schoolerp-XXXX.dump schoolerp_check
    DB_NAME=schoolerp_check .venv/bin/python manage.py check_rls
Then `sudo -u postgres dropdb schoolerp_check`. Keep copies OFF the server too (the cron file shows rsync).
Why a special backup role: the tables use row-level security, which also applies to the table owner, so an ordinary
backup is refused. `db/backup-role.sql` creates a read-only role that can see every row.

## 8. Updating to a new version
    sudo systemctl stop school-erp school-erp-worker
    (take a backup first!)  copy the new files over /srv/school-erp
    set -a; . /etc/school-erp.env; set +a
    .venv/bin/pip install -r requirements-prod.txt
    .venv/bin/python manage.py migrate --database=owner
    .venv/bin/python manage.py check_rls
    sudo systemctl start school-erp school-erp-worker

## Security checklist
- Firewall: allow only 22, 80, 443 (`sudo ufw allow OpenSSH && sudo ufw allow 80,443/tcp && sudo ufw enable`).
- PostgreSQL must not be reachable from the internet (the default Ubuntu setup listens on localhost only).
- Login attempts are limited (LOGIN_RATE). With several workers each keeps its own count, so the effective limit is a bit higher.
- Staff and parents created by the admin or by import get a temporary password and must change it at first login.
- Keep the server updated: `sudo apt update && sudo apt upgrade` monthly.

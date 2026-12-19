# Nimbus iSukulu (Django) - Windows setup, no admin rights needed

Django 5.2 + Django REST Framework + PostgreSQL (your existing install) + React (pre-built, served by Django).
Every school's data is separated by PostgreSQL row-level security as well as by the application.

## What works
- **School admin** sets everything up: academic years and terms, grade levels, classes, subjects, grading scale,
  staff and parent accounts, which teacher teaches which subject in which class, students, guardians and family
  links, fee items, and the payment instructions parents see.
- **Bulk import** (admin): load students with their guardians, and staff, from Excel or CSV. The file is checked first and
  every problem is listed by row; nothing is imported until the whole file is clean. Siblings share one guardian.
  Parent logins can be created automatically, with temporary passwords you download once.
- **Passwords**: accounts created by the admin or by import use a temporary password and must choose their own at first
  login. The admin can reset a forgotten password. Everyone can change their own. Login attempts are rate-limited.
- **Subject teacher** enters scores for the classes and subjects assigned to them, then submits.
- **Class teacher** sees every subject for their class, can fix a score, return one subject to its teacher with a
  reason, then compiles the class for the headmaster.
- **Headmaster** sees where every class stands, reviews a compiled class, then approves (releases to parents) or
  returns it to the class teacher with a reason.
- **Report cards (PDF)**: one student or a whole class in a single printable PDF (position, average, grades, comments),
  for the admin, headmaster and class teacher. Parents download their own child's. Approved results only.
- **Parents** see their children, fee balances, invoices, payments and approved results.
- **Bursar** generates term invoices from the fee items, records payments (cash, bank, mobile money, card) and can void a
  mistake (never deleted). Summary of billed / collected / outstanding.
- **Year-end promotion** (admin): move a class up (untick repeaters) or graduate it. Past results and invoices stay put.
- **WhatsApp messages to parents**: when results are released, an invoice is issued, a payment is received, and fee reminders
  (sent by the bursar). Has a Test mode that shows exactly what parents would get without sending anything. Failed messages
  retry by themselves; every message is kept in an outbox. See docs/WHATSAPP_SETUP.md. (Tested against a simulated WhatsApp
  server, not yet against Meta's real service.)
- **Online payments by parents**: MTN, Airtel and Zamtel mobile money (card optional) through Lipila. A payment is recorded only
  after the provider itself confirms it, exactly once, with a WhatsApp receipt. Has a Test mode with a built-in simulator,
  so the whole flow can be rehearsed with no merchant account. Bursar can export every attempt for reconciliation. See
  docs/ONLINE_PAYMENTS.md. (Tested in Test mode and against a simulated Lipila, not yet against Lipila's real service.)
- Every status change and score adjustment is kept in an audit trail. Backups and a production setup guide are included.

## Selling and collecting (platform side)
- Public page: `/welcome` (the landing page, from `landing/index.html`). Sign-in stays at `/login`.
- Schools are billed per term by pupil band (Starter K3,500 / Growth K6,500 / Large K10,000, PROPOSED: confirm before publishing).
  Each school has a 30-day free trial, 7 days of grace after a term, then its writes are blocked (reads still work).
- The platform admin bills and records payments on the server with `issue_subscription_invoice`,
  `record_subscription_payment` and `subscription_report`. See docs/ONBOARDING_AND_BILLING.md.
- Set PLATFORM_MOMO_NUMBER, PLATFORM_BANK_* in the server environment file before the first invoice.

## What is NOT built yet
Automatic collection of school subscriptions (manual recording for now; MTN direct is next),
SMS, automatic refunds, other payment providers, payroll screens, attendance screens,
a school logo on report cards, the double-entry ledger, a term-closing lock. A student who joins a class AFTER its results
were submitted gets no results for that term (the finished class is never reopened for one late joiner).

## Demo logins (dev only). Password for all: ChangeMe123!
School code `school-a` (and the same names @school-b.test for `school-b`)
| Role | Email | Notes |
|------|-------|-------|
| School admin | admin@school-a.test | sets up everything |
| Headmaster | headmaster@school-a.test | approves results |
| Bursar | finance@school-a.test | invoices and payments |
| Class + subject teacher | teacher1@school-a.test | leads 8A, teaches Maths and English in 8A |
| Class + subject teacher | teacher2@school-a.test | leads 8B, teaches Maths and English in 8B |
| Subject teacher only | teacher3@school-a.test | Science and Social Studies in 8A and 8B |
| Parent | parent1@school-a.test | two children (Alice, Chanda) |
| Parent | parent2@school-a.test | one child (Brian) |
Try the chain: teacher1 + teacher2 + teacher3 enter and submit all four subjects for a class -> that class's teacher
compiles -> headmaster approves -> the parent sees the results and downloads the report card.

## FIRST-TIME SETUP
1. Python 3.10+ (`python --version`; else install from python.org with "Install Now", tick "Add to PATH").
2. Create the database and roles once (use your Postgres version folder). Skip if already done:
       & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -f db\admin-setup-existing-postgres.sql
3. In PowerShell, in the project folder:
       python -m venv .venv
       $py = ".\.venv\Scripts\python.exe"
       & $py -m pip install -r requirements.txt
       & $py manage.py migrate --database=owner
       & $py manage.py seed_demo
       & $py manage.py check_rls
       & $py manage.py runserver
4. Open http://localhost:8000
5. (Only if you use WhatsApp messages) In a SECOND PowerShell window, in the same folder:
       $py = ".\.venv\Scripts\python.exe"
       & $py manage.py send_notifications
   Leave it open: it sends queued WhatsApp messages and confirms online payments. Start with Test mode (admin > WhatsApp > Setup, and admin > Online payments > Setup).

## UPGRADING an existing copy (your data is kept)
Stop the server (Ctrl+C), extract the new zip over the old folder (Replace; your .venv is not in the zip), then:
       $py = ".\.venv\Scripts\python.exe"
       & $py -m pip install -r requirements.txt     # NEW: one more package (cryptography, to protect WhatsApp tokens)
       & $py manage.py migrate --database=owner
       & $py manage.py seed_demo                    # safe to repeat
       & $py manage.py check_rls                    # expect: All 26 tenant tables are protected.
       & $py manage.py runserver
Then press Ctrl+F5 in the browser.

## Bulk import: how to
Admin menu > Bulk import. Download the template, fill it in, press "Check file", fix anything listed, then "Import now".
- Create the classes first; each student's class must exist.
- Re-importing the same file updates students (matched by admission number); it never duplicates them or guardians.
- In Excel, format phone columns as Text so the leading 0 is kept (a lost leading 0 is repaired for 9-digit mobile numbers).
- The temporary passwords are shown ONCE after the import: download the list and hand them out.

## Backups (do this before real data goes in)
The tables use row-level security, which also applies to their owner, so an ordinary backup is refused. Create the
read-only backup role once (needs the postgres admin password):
       & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -d schoolerp -f db\backup-role.sql
Take a backup:   .\scripts\backup.ps1        (files go to .\backups, 30 days kept; copy them OFF this computer too)
Restore into a NEW database to check it:   .\scripts\restore.ps1 -File .\backups\<file>.dump -NewDb schoolerp_check
Schedule nightly (the PC must be on):  schtasks /Create /SC DAILY /ST 20:00 /TN "SchoolERP backup" /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\full\path\scripts\backup.ps1"
(The Linux versions, scripts/backup.sh and restore.sh, were tested on Ubuntu. The Windows scripts mirror them but were not
run on Windows: test one backup and one restore before relying on them. Managed laptops may block scheduled tasks.)
**A laptop is not a server.** For a real school use docs/DEPLOYMENT.md (Ubuntu server, HTTPS, automatic backups).

## Real schools (not demo)
    & $py manage.py create_school --slug st-marys --name "St Mary's" --admin-email head@stmarys.example --admin-password "a-strong-password"
Log in with that school code and build everything from the admin's Dashboard "Setup checklist". Do not run seed_demo.
Always migrate with `--database=owner` (the running app uses the restricted school_app role on purpose).

## Rules that keep schools separated
1. Every school-owned model extends `tenancy.models.TenantModel`.
2. Every such table needs `enable_rls("<table>")` in a migration (see students/migrations/0002_rls.py).
3. Run `check_rls` after every migration; it lists any table that was forgotten.
4. Never connect the app as school_owner.

## Editing the screens (optional, needs Node)
React source is in frontend/src, built files in frontend/dist. Install Node (a portable .zip from nodejs.org works:
unzip, then `$env:Path = "C:\path\to\node;" + $env:Path`), then in frontend run `npm install` and `npm run build`.

## Troubleshooting
- `role "school_app" does not exist`: setup step 2 not done.   - `password authentication failed`: set APP_DB_PASSWORD / OWNER_DB_PASSWORD.
- `ModuleNotFoundError: openpyxl / reportlab / cryptography`: run `& $py -m pip install -r requirements.txt` (upgrade step).
- Different Postgres port: `$env:DB_PORT = "5433"` first (also DB_HOST, DB_NAME).   - pip blocked: ask IT, do not work around it.
- Login says "Too many attempts": wait a minute (limit is 10 attempts per minute per address).
- "You must change your temporary password": log in on the website and choose a new password.
- Messages stay "Queued", or an online payment stays "Waiting" after the parent approved it: the background worker is not running (setup step 5).
- A screen shows an old version: press Ctrl+F5.   - Start over: in psql as postgres `DROP DATABASE schoolerp;` then redo setup.

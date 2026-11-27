# Connecta CRM – local demo (BIS Task 9) – work in progress

1. Mac: open Terminal in this folder and run `bash run.sh`. Windows: double-click `run.bat`.
   The first run needs internet once to install Flask. See HOW_TO_RUN.txt.
2. Open http://127.0.0.1:5000 in the browser (not `localhost:5000` – on a Mac that is AirPlay).
3. Stop with `Ctrl+C`. Checks: `.venv/bin/pip install pytest && .venv/bin/python -m pytest -q`

Every page needs a login. For a class demo without login start it with `DEMO_MODE=1 bash run.sh`
(Windows: `set DEMO_MODE=1` and then `run.bat`).

Demo accounts (password for all: `demo1234`):
`owner@example.kz` (Admin), `dana@example.kz` / `timur@example.kz` (Manager),
`store@example.kz` (Warehouse), clients by phone `+77010000001` … `+77010000003`.

Forgot password: Log in → "Forgot password?". Without a mail server the e-mail is saved in the folder
`outbox/` (double-click the `.eml` file). For real e-mails set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`,
`SMTP_PASSWORD`, `SMTP_FROM` before `bash run.sh`.

## Real product: PostgreSQL in the cloud, accounts by e-mail, backups (Dias)
- **Database:** without settings the CRM uses the SQLite file `connecta.db` (demo, tests, no internet).
  Copy `.env.example` to `.env` and put `DATABASE_URL=postgresql://…` there (Neon / Supabase) → the same
  pages run on PostgreSQL (`connecta_crm_pg.sql`, built by itself on the first start). `.env` is never sent to GitHub.
- **Move the demo data to the cloud:** `.venv/bin/python -m features.backup` (backup of SQLite), then with
  `DATABASE_URL` set: `.venv/bin/python -m features.backup restore backups/connecta_….sql`.
- **Accounts by e-mail:** "Create an account" (client signs up, confirms the e-mail by a link, logs in by phone
  or e-mail), "Invite" (the Admin invites an employee, who chooses his own password), "Forgot password?" for clients.
- **Backups:** page Backups (Admin): make, download, restore (all or nothing). Every night:
  `.venv/bin/python -m features.backup` in cron / Task Scheduler.
- Tests on PostgreSQL: `TEST_DATABASE_URL=postgresql://…/empty_test_db .venv/bin/python -m pytest -q`
  (never the real database: it is deleted for every test).

## Demo order for the presentation
Home → New order (create an order live) → Orders (open it) → Tables → Database (ERD) →
SQL → Rule tests (run all) → Log in (roles) → Tasks / Add client → Warehouse → DB check →
Log in as `owner@example.kz` → Audit, Bans and Reports (only the Admin) → Next steps → Reset demo data.

## Who made what
| Part | File | Student |
|---|---|---|
| App, orders, status buttons, database file; sales report, views and indexes; design (light / dark theme, cursor spotlight) | `app.py`, `db.py`, `connecta_crm.sql`, `features/reports.py`, `static/` | Akezhan Bekov |
| Login with passwords (hash); order history, repeat an order / the last order | `features/login.py`, `features/reorder.py` | Zhengilmes Aslanbek |
| DB check: rules of every column, bad data tests, soft delete + restore; account archive (clients and employees); login required; detailed audit log | `features/check.py`, `features/access.py` | Bekberdiuly Almas |
| Tasks (new / complete / reopen; search and filters by manager and status; order of tasks – a task waits for another), Add client with duplicate warning | `features/tasks.py` | Zhumash Assylbek |
| Warehouse: registration, products, deliveries; search / filter, find a product by barcode (scanner, camera or typed); password reset by e-mail | `features/warehouse.py`, `features/products.py`, `features/password_reset.py` | Kozlov Danil |
| Access by role, ban, client account (`/me`); audit only for the Admin, ban report, lock after 5 wrong passwords; PostgreSQL (cloud), accounts by e-mail with confirmation, backups | `features/access.py`, `features/client.py`, `features/security.py`, `db_pg.py`, `connecta_crm_pg.sql`, `features/accounts.py`, `features/backup.py` | Jamalov Dias |

Every file in `features/` is added to the app automatically (see `features/__init__.py`).

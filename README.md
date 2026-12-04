# Connecta CRM – a CRM system for a small business

| | |
|---|---|
| **Lecture** | Friday (9-12) |
| **Group** | CRM For Small business |
| **Team number** | 5 |
| **Project** | Connecta CRM – a CRM system for a small business |
| **Working site** | https://connectacrm.pythonanywhere.com |

## Team

| Student ID | GitHub username | Contribution |
|---|---|---|
| 24B030289 | [ak3zh](https://github.com/ak3zh) | Database (schema v1 – v2.9, triggers, views, indexes), Flask base of the site, orders and statuses, sales report, design, joining the parts of the team, hosting, project documents |
| 24B031701 | [Vilencea](https://github.com/Vilencea) | DB check (column rules, bad data tests), soft delete and restore, account archive, login required, audit log, several businesses in one account |
| 24B031731 | [diasovpn2](https://github.com/diasovpn2) | Access by roles, ban for too many requests, client cabinet, lock after 5 wrong passwords, PostgreSQL, accounts by e-mail, backups, real e-mails (Gmail) |
| 24B070185 | [Danil943947](https://github.com/Danil943947) | Warehouse, products and deliveries, search by barcode, password reset and change by e-mail |
| 24B031783 | [Aslanz200](https://github.com/Aslanz200) | Login with password hashes, order history, repeat an order, invoice (Word / txt) |
| 24B031801 | [AssylbekZhumash](https://github.com/AssylbekZhumash) | Tasks (search, filters, order of tasks), add client with duplicate warning, client list and client card (user flow) |

## What the system does

Connecta CRM is a web system for a small wholesale company in Kazakhstan. It keeps clients, products, orders,
the warehouse and the tasks of managers in one database. The main action: a sales manager creates a new order
for a client. Prices are in tenge (₸), phones are Kazakh (+7). One login can work in several businesses.

Roles: **Owner (Admin)**, **Manager**, **Warehouse worker**, **Client** – every role sees only its own pages.

## Demo components

| Component | Status | Where |
|---|---|---|
| 5 or more functions | Works | Orders with several products and statuses; clients and client card; tasks; warehouse with barcodes; sales report; invoice (.docx / .txt); sign up and e-mail confirmation; password reset; several businesses; backups |
| Multi-language | Works | English, Russian, Kazakh: the switch **EN / RU / KZ** at the top of every page (`?lang=en`, `?lang=ru`, `?lang=kk`); the site remembers the choice. Translated: menu, home, orders, new order, order page, login. Code: `src/features/i18n.py`, tests: `tests/test_i18n.py` |
| Search | Works | Clients (name, company, phone), tasks (text, manager, status), warehouse (name, barcode by scanner / camera / typed) |
| Admin panel | Works | Owner only: Tables, SQL, Audit log, Bans, Reports, Backups, Mail, Invite, My businesses |

## How to run

You need **Python 3** (we use Python 3.13) and internet once, to install Flask.

**Mac / Linux**

```bash
bash run.sh
```

**Windows:** double-click `run.bat`.

Then open http://127.0.0.1:5000 (on a Mac not `localhost:5000` – that port is used by AirPlay). Stop: `Ctrl+C`.
Step by step for beginners: [HOW_TO_RUN.txt](HOW_TO_RUN.txt).

**Settings:** copy `.env.example` to `.env` (optional). Without `.env` the site uses the SQLite file `connecta.db` (made automatically from `seed/connecta_crm.sql`)
and keeps e-mails in the folder `outbox/`. Real passwords are only in `.env`, which is never sent to GitHub.

**Demo accounts** (sample data only, password `demo1234` on your own computer; on the working site the passwords
were changed – ask the team lead):

| Who | Login |
|---|---|
| Owner (Admin) | `owner@example.kz` or `+77010000100` |
| Manager | `dana@example.kz`, `timur@example.kz` |
| Warehouse | `store@example.kz` |
| Client | `+77010000001` or `aru@example.kz` |

For a class demo without login: `DEMO_MODE=1 bash run.sh`.

**Tests**

```bash
.venv/bin/pip install pytest
```

```bash
.venv/bin/python -m pytest -q
```

## Repository

| Folder / file | What is inside |
|---|---|
| `src/` | The code: `app.py`, `db.py`, `db_pg.py`, `features/`, `templates/`, `static/` (every file in `src/features/` is one part of the system and is connected automatically) |
| `seed/` | Database schema and the demo data: `connecta_crm.sql` (SQLite), `connecta_crm_pg.sql` (PostgreSQL) |
| `tests/` | Automatic tests (pytest) |
| `docs/` | Aim and objectives, competitors, SWOT, use-case, ER and architecture diagrams |
| `AI_USAGE.md` | Which AI tools we used and what we checked |
| `.env.example` | Example of the settings (no real passwords) |
| `run.sh`, `run.bat`, `requirements.txt` | Start the site (Mac / Linux, Windows) |
| `wsgi.py`, `DEPLOY_PYTHONANYWHERE_RU.txt` | Running on the free hosting PythonAnywhere |
| `HOW_TO_RUN.txt`, `MAIL_SETUP_RU.txt` | Step-by-step guides: start the site, real e-mails through Gmail |

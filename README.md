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
| 5 or more functions | Works | Orders with several products and statuses; clients and client card; tasks; warehouse with barcodes; sales report, ABC analysis and profit; files for the accountant (CSV); what to buy (suppliers); invoice (.docx / .txt) with VAT; sign up and e-mail confirmation; password reset; several businesses; backups |
| Multi-language | Works | English, Russian, Kazakh: the switch **EN / RU / KZ** at the top of every page (`?lang=en`, `?lang=ru`, `?lang=kk`); the site remembers the choice. Translated: menu, home, orders, new order, order page, login. Code: `src/features/i18n.py`, tests: `tests/test_i18n.py` |
| Search | Works | Clients (name, company, phone), tasks (text, manager, status), warehouse (name, barcode by scanner / camera / typed) |
| Admin panel | Works | Owner only: SQL, Audit log, Bans, Reports (sales, ABC analysis, profit, for the accountant), Backups, Mail, Invite, My businesses |

## Made for Kazakhstan

What makes Connecta different from a usual CRM (code: `src/kz.py`, tests: `tests/test_kz.py`):

| Feature | What it does | Where |
|---|---|---|
| Who to call today | The system finds regular clients whose next order is late: usual gap = (last order − first order) / (orders − 1); late = 1.25 × the usual gap and 3+ days more | Home page |
| WhatsApp texts in Russian and Kazakh | One click opens WhatsApp with a ready message: about the order (the text depends on its status) or "time to order again" | Order page, Home page |
| Sum in words | "Пятьдесят шесть тысяч девятьсот тенге 00 тиын" / "Елу алты мың тоғыз жүз теңге 00 тиын", as on real invoices | Order page, invoice (.docx / .txt) |
| Kaspi QR (demo) | A QR code with the invoice number and the sum, made with the Python standard library only. A real Kaspi QR is given to a shop by Kaspi Pay after it connects | Order page, Word invoice |
| BIN / IIN check | 12 digits, the last one is a check digit (weights 1..11, mod 11). The form says it first; the database CHECK rule `clients_bin_check` has the last word | Add client, client card, invoice, Rule tests |
| VAT 16% (НДС) | From 1 January 2026 VAT in Kazakhstan is 16% (it was 12%). The owner marks the business as a VAT payer (`businesses.vat_payer`); prices include VAT, so the order page and the invoice show "including VAT 16%" = total × 16 / 116 (`db.vat_in`) | For the accountant page, order page, invoice (.docx / .txt), orders CSV |
| Client debts ("в долг") | A wholesale client often gets the goods first and pays later, in parts (cash, Kaspi, bank transfer). New → Delivered = on credit; the table `payments` keeps every payment; owed = total − paid. TRIGGERS: no payment for a cancelled order, payments never more than the order total. The "Paid" status pays the rest | Debts page (biggest debts first, WhatsApp reminder RU / KZ), order page, client card, Rule tests |

## Business analytics (Database 3.0)

Pages of the owner under **Reports** (tabs: Sales report / ABC analysis / Profit / For the accountant) and the page
**What to buy** (owner, managers, storekeeper). Code: `src/features/analytics.py`, `src/features/purchases.py`;
tests: `tests/test_purchases.py`.

| Feature | What it does | Where |
|---|---|---|
| ABC analysis | Products and clients sorted by revenue with a running share: **A** = the first ones that give 80% of the money, **B** = the next 15%, **C** = the last 5%. Below: products that did not sell at all and the money that lies on the shelf (stock × cost price) | Reports → ABC analysis |
| Profit | Profit = sale price − cost price (`products.cost_price`) for every product sold, per product and per client, with the margin. Products without a cost price are not counted, and the page says how much revenue that is | Reports → Profit |
| Files for the accountant | Orders, payments (for a month) and debts (today) as CSV for Excel: `;` between columns, a BOM for Cyrillic letters, a comma in sums; the orders file has the VAT column for a VAT payer | Reports → For the accountant |
| What to buy | Sales of the last 30 days → sold per day → how many days the stock lasts. A product is listed when it ends before the supplier can bring a new delivery (`suppliers.lead_days`) + 3 days; buy enough for the delivery time + 14 days. Grouped by supplier with the sum and a ready WhatsApp order in Russian / Kazakh | What to buy |
| Suppliers | Table `suppliers` (name, phone, days to deliver). TRIGGER `business_product_supplier`: a product gets a supplier only of its own business. CHECK: cost price > 0, days 1..60 | What to buy, Rule tests |

## How to run

You need **Python 3** (we use Python 3.13) and internet once, to install Flask.

**Mac / Linux**

```bash
bash run.sh
```

**Windows:** double-click `run.bat`.

Then open http://127.0.0.1:5000 (on a Mac not `localhost:5000` – that port is used by AirPlay). Stop: `Ctrl+C`.
Step by step for beginners: [docs/guides/HOW_TO_RUN.txt](docs/guides/HOW_TO_RUN.txt).

**Settings:** copy `.env.example` to `.env` (optional). Without `.env` the site uses the SQLite file `connecta.db` (made automatically from `seed/connecta_crm.sql`)
and keeps e-mails in the folder `outbox/`. Real passwords are only in `.env`, which is never sent to GitHub.

**Demo accounts** (sample data only, password `demo1234` on your own computer; on the working site the passwords
were changed – ask the team lead):

| Who | Login |
|---|---|
| Owner (Admin) | `owner@example.kz` or `+77010000100` |
| Manager | `dana@example.kz`, `timur@example.kz`, `aliya@example.kz`, `marat@example.kz` |
| Warehouse | `store@example.kz` |
| Client | `+77010000001` or `aru@example.kz` |
| Dala Electronics (3rd business) | managers `saule@example.kz`, `daniyar@example.kz`; warehouse `bolat@example.kz` |

For a class demo without login: `DEMO_MODE=1 bash run.sh`.

**Tests**

```bash
.venv/bin/pip install pytest
```

```bash
.venv/bin/python -m pytest -q
```

## Secrets, seed data and settings

- **No secrets in the repository.** The real settings (`SECRET_KEY`, the Gmail app password, `DATABASE_URL`) are only in the file `.env`,
  which is in `.gitignore`. `.env` and the database file `connecta.db` were never committed – check: `git log --all -- .env connecta.db` prints nothing.
- **`.env.example`** lists every setting with a placeholder value (`your-16-letter-app-password`, `paste-the-random-text-here` …);
  all lines are commented out. Without `.env` the site works: SQLite file `connecta.db`, e-mails saved in `outbox/`.
- **Seed data:** `seed/connecta_crm.sql` (SQLite) and `seed/connecta_crm_pg.sql` (PostgreSQL) – the schema (16 tables, 22 triggers,
  3 views, 18 indexes) and a small fictional sample: 2 businesses, 4 employees, 4 clients, 4 products, 4 orders, 3 tasks,
  4 suppliers (with cost prices of the products).
  The column `clients.bin` (BIN / IIN) is added to an older working database by `ALTER TABLE` on start (`db.add_new_columns`),
  so its data stays; `python seed/add_more_demo_data.py --bins` fills in the demo BINs there.
  The same way the table `payments` (client debts) is added on start (`db.add_new_tables`, the block between
  `-- PAYMENTS begin` and `-- PAYMENTS end` of the schema file): every order that was already paid gets one payment of its total.
  `seed/demo_debts.sql` has 8 demo orders delivered on credit (orders 7001–7008, some paid in part); it is loaded with the
  bigger demo data, and `python seed/add_more_demo_data.py --debts` adds it to a working database.
  The block `-- PURCHASES begin` … `-- PURCHASES end` (table `suppliers`, columns `products.cost_price`, `products.supplier_id`,
  `businesses.vat_payer`, the supplier trigger) is added on start the same way. `seed/demo_purchases.sql` has 3 more suppliers and
  the cost prices of the bigger demo data; `python seed/add_more_demo_data.py --purchases` adds suppliers, cost prices and VAT payers
  to a working database.
- **Bigger demo data:** `seed/more_demo_data.sql` adds a 3rd business (Dala Electronics), 5 employees, 50 clients, 60 products
  (with EAN-13 barcodes), 150 orders with 354 order lines and status history (September – December 2026) and 32 tasks.
  It is made by `seed/make_more_demo_data.py` (fixed random seed, so the file is the same every time) and loaded after the sample
  data, so all database rules (triggers) check it too. `run.sh` / `run.bat` build `connecta.db` from both files on the first start;
  the owner's button **Reset demo data** builds it again. The tests use only the small sample (`tests/conftest.py`),
  except `tests/test_more_demo_data.py`.
- **Adding it to a working database** without losing changes: `python seed/add_more_demo_data.py` – it adds only new rows,
  stops if any of its IDs or e-mails are already used, makes a backup copy of `connecta.db` first and gives the new employees
  random passwords (add `--demo-passwords` for `demo1234`).
- **Demo passwords:** all sample accounts use `demo1234`; the database keeps only its scrypt hash (`password_hash`).
  On the working site on the internet these passwords were changed.
- Automatic test: `tests/test_deploy.py::test_no_secrets_in_git` checks that `.env` is ignored and not in git and that `.env.example` has no real values.

## Repository

| Folder / file | What is inside |
|---|---|
| `src/` | The code: `app.py`, `db.py`, `db_pg.py`, `features/`, `templates/`, `static/` (every file in `src/features/` is one part of the system and is connected automatically) |
| `seed/` | Database schema and the demo data: `connecta_crm.sql` (SQLite), `connecta_crm_pg.sql` (PostgreSQL); bigger demo data `more_demo_data.sql` with its generator and loader |
| `tests/` | Automatic tests (pytest) |
| `docs/` | Aim and objectives, competitors, SWOT, use-case, ER and architecture diagrams; `docs/guides/` – step-by-step guides (start, Gmail, hosting) |
| `AI_USAGE.md` | Which AI tools we used and what we checked |
| `.env.example` | Every setting with a placeholder value, all lines commented out (no real passwords) |
| `.gitignore` | Keeps `.env`, `connecta.db`, `.venv/`, `outbox/` and `backups/` out of git |
| `run.sh`, `run.bat`, `requirements.txt` | Start the site (Mac / Linux, Windows) |
| `wsgi.py` | Running on the free hosting PythonAnywhere (guide: `docs/guides/DEPLOY_PYTHONANYWHERE_RU.txt`) |

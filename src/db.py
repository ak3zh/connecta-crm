"""Database helpers for Connecta CRM.

connect()          - normal connection (foreign keys ON)
connect_readonly() - read-only connection for the live SQL box
reset_db()         - delete connecta.db and rebuild it from connecta_crm.sql
add_history(), change_order_status() - order status rules used by app.py and by features
create_order()                     - save a new order in ONE transaction (New order page, Repeat order)
business_id()                      - the business chosen by the logged-in person (2.9, several businesses)
ORDER_LISTENERS                    - functions called after an order is saved or its status changed
                                     (features/mail.py sends the e-mail to the client)
ean13_ok(), new_barcode()           - EAN-13 barcodes of products
add_payment(), money_of(), debts() - client debts: payments of an order, what is still owed (PAYMENTS)
VAT_RATE, vat_in(), is_vat_payer() - VAT (НДС 16%) inside a total, for a business that pays VAT (PURCHASES)

Two databases, the same pages:
  - no DATABASE_URL            -> SQLite, the file connecta.db (class demo, tests, no internet needed);
  - DATABASE_URL=postgresql://... (in the file .env or in the environment) -> a real PostgreSQL server
    (Neon / Supabase), built from connecta_crm_pg.sql. db_pg.py (Dias) makes the sqlite3 code work there.
"""
import os
import sqlite3
from datetime import datetime
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))  # src/ – the code
ROOT = os.path.dirname(HERE)                        # the project folder: .env, connecta.db, outbox/, backups/
SQL_FILE = os.path.join(ROOT, "seed", "connecta_crm.sql")   # source of truth: schema + sample data
DB_PATH = os.path.join(ROOT, "connecta.db")         # tests change this to a temp file
PG_SQL_FILE = os.path.join(ROOT, "seed", "connecta_crm_pg.sql")
# The bigger demo data (3rd business, ~50 clients, ~60 products, ~150 orders): plain INSERTs for SQLite and PostgreSQL,
# loaded after the small sample data. The tests switch it off (tests/conftest.py): they check the small sample data.
MORE_SQL_FILE = os.path.join(ROOT, "seed", "more_demo_data.sql")
MORE_DEMO_DATA = True
# Demo orders delivered on credit ("в долг", some paid in part): made by seed/make_more_demo_data.py too.
DEBTS_SQL_FILE = os.path.join(ROOT, "seed", "demo_debts.sql")
# Suppliers, cost prices and VAT payers of the bigger demo data (Database 3.0)
PURCHASES_SQL_FILE = os.path.join(ROOT, "seed", "demo_purchases.sql")
ENV_FILE = os.path.join(ROOT, ".env")              # local settings with passwords: NOT in git (.gitignore)


def load_env(path=ENV_FILE):
    """Read KEY=VALUE lines of .env into the environment (a value already set in the environment wins)."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()
DATABASE_URL = os.environ.get("DATABASE_URL") or None   # tests set it to None (SQLite) or TEST_DATABASE_URL


def using_postgres():
    return bool(DATABASE_URL and DATABASE_URL.startswith(("postgres://", "postgresql://")))


def database_name():
    """For the pages: which database is used, without the password."""
    if not using_postgres():
        return "SQLite (connecta.db)"
    from urllib.parse import urlsplit
    parts = urlsplit(DATABASE_URL)
    return f"PostgreSQL ({parts.hostname}/{parts.path.lstrip('/')})"


def connect():
    """Open the database. isolation_level=None means WE write BEGIN / COMMIT / ROLLBACK."""
    if using_postgres():
        import db_pg
        return db_pg.Connection(DATABASE_URL)
    conn = sqlite3.connect(DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row                   # rows can be read like dicts: row["phone"]
    conn.execute("PRAGMA foreign_keys = ON;")        # SQLite has foreign keys OFF by default
    return conn


def connect_readonly():
    """Open the database in read-only mode (file:connecta.db?mode=ro). Any write fails."""
    if using_postgres():
        import db_pg
        return db_pg.Connection(DATABASE_URL, readonly=True)
    uri = "file:" + quote(DB_PATH) + "?mode=ro"     # quote() makes spaces in the path safe
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def reset_db():
    """Rebuild connecta.db from connecta_crm.sql (all demo changes are lost)."""
    if using_postgres():
        import db_pg
        db_pg.reset(DATABASE_URL, PG_SQL_FILE, *more_demo_files())
    else:
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        with open(SQL_FILE, encoding="utf-8") as f:
            script = f.read()
        conn = connect()
        conn.executescript(script)
        for path in more_demo_files():
            with open(path, encoding="utf-8") as f:
                conn.executescript(f.read())
        conn.close()
    conn = connect()
    try:
        fill_payments(conn)                          # the sample orders that are Paid / Delivered are paid in full
    finally:
        conn.close()


def more_demo_file():
    """seed/more_demo_data.sql if the bigger demo data is on and the file is there, else None."""
    return MORE_SQL_FILE if MORE_DEMO_DATA and os.path.exists(MORE_SQL_FILE) else None


def more_demo_files():
    """The bigger demo data, its orders on credit and its suppliers / cost prices (only when the bigger demo data is on)."""
    if not more_demo_file():
        return []
    return [MORE_SQL_FILE] + [path for path in (DEBTS_SQL_FILE, PURCHASES_SQL_FILE) if os.path.exists(path)]


NEWEST = ("password_resets", "archive_cleanup_users", "v_client_sales", "account_tokens", "business_members")


def ensure_db():
    """Create connecta.db if it does not exist yet, or rebuild it if it was made from an OLD connecta_crm.sql
    (the newest parts: password resets 2.5, the account archive 2.6, the report views 2.7, e-mail confirmation 2.8,
    several businesses 2.9)."""
    if using_postgres():
        import db_pg
        if not db_pg.is_current(DATABASE_URL, NEWEST):
            reset_db()
        add_new_columns()
        return
    if os.path.exists(DB_PATH):
        conn = connect()
        is_new = conn.execute(f"SELECT COUNT(*) FROM sqlite_master WHERE name IN ({', '.join('?' * len(NEWEST))})",
                              NEWEST).fetchone()[0] == len(NEWEST)
        conn.close()
        if is_new:
            add_new_columns()
            return
    reset_db()


def add_new_columns():
    """New columns and tables are ADDED to a working database (ALTER TABLE, CREATE TABLE), so its data is kept –
    not rebuilt: CLIENTS.bin – the BIN / IIN with its CHECK rule (kz.py); PAYMENTS – client debts;
    PURCHASES – suppliers, PRODUCTS.cost_price / supplier_id, BUSINESSES.vat_payer."""
    import kz
    conn = connect()
    try:
        columns = [col["name"] for col in conn.execute("PRAGMA table_info(clients)")]
        if "bin" not in columns:
            run = getattr(conn, "execute_raw", conn.execute)          # PostgreSQL: the SQL exactly as written
            run(f"ALTER TABLE clients ADD COLUMN bin VARCHAR(12) "
                f"CONSTRAINT clients_bin_check CHECK ({kz.bin_check_sql(using_postgres())})")
    finally:
        conn.close()
    add_new_tables()


def schema_block(name):
    """A part of the schema file between "-- NAME begin" and "-- NAME end" (PAYMENTS, PURCHASES): the same SQL
    builds a new database and adds the part to a working one."""
    with open(PG_SQL_FILE if using_postgres() else SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    start = script.index(f"-- {name} begin")
    return script[start:script.index(f"-- {name} end", start)]


def payments_block():
    return schema_block("PAYMENTS")


def table_exists(conn, name):
    """True if the table is in the database (SQLite: sqlite_master; PostgreSQL: to_regclass)."""
    if using_postgres():
        return conn.raw.execute("SELECT to_regclass($1) IS NOT NULL", (f"public.{name}",)).fetchone()[0]
    return conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone()[0] > 0


# Parts of the schema added after the database could already be in use: (its table, the block name in the schema file)
NEW_PARTS = [("payments", "PAYMENTS"), ("suppliers", "PURCHASES")]


def run_block(conn, block):
    """Run one schema block in ONE transaction: all of it or nothing."""
    if using_postgres():
        import db_pg
        conn.execute_raw("BEGIN")
        try:
            for statement in db_pg.statements(block):
                conn.execute_raw(statement)
            if table_exists(conn, "schema_catalog"):                       # the CREATE texts for the pages
                for row in db_pg.catalog_rows(block):
                    conn.raw.execute("INSERT INTO schema_catalog VALUES ($1, $2, $3, $4)", row)
            conn.execute_raw("COMMIT")
        except Exception:
            conn.rollback()
            raise
    else:
        conn.executescript("BEGIN;\n" + block + "\nCOMMIT;")


def add_new_tables():
    """New parts for a database made before they existed: PAYMENTS (client debts; every order that was already
    paid gets one payment of its total) and PURCHASES (suppliers, cost prices, VAT payer). Each part: its tables,
    columns, indexes and triggers in ONE transaction."""
    conn = connect()
    try:
        for table, name in NEW_PARTS:
            if not table_exists(conn, table):
                run_block(conn, schema_block(name))
                if table == "payments":
                    fill_payments(conn)
    finally:
        conn.close()


# Orders that were paid before PAYMENTS existed (or in the sample data): the status went to Paid, no payment row
PAID_WITHOUT_PAYMENT_SQL = """SELECT o.order_id, o.total_amount, h.changed_at, h.changed_by
FROM orders o JOIN order_status_history h ON h.order_id = o.order_id AND h.new_status = 'Paid'
WHERE o.status <> 'Cancelled'
  AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id = o.order_id)
ORDER BY o.order_id, h.history_id"""


def fill_payments(conn):
    """One payment of the full total (method 'Paid button', on the day of the Paid status) for every order that
    became Paid but has no payment yet. Orders delivered on credit never had the Paid status: they stay owed.
    Returns how many payments were added."""
    rows, seen = [], set()
    for row in conn.execute(PAID_WITHOUT_PAYMENT_SQL).fetchall():
        if row["order_id"] not in seen:
            seen.add(row["order_id"])
            rows.append(row)
    if not rows:
        return 0
    conn.execute("BEGIN")
    try:
        next_payment = conn.execute("SELECT COALESCE(MAX(payment_id), 0) + 1 FROM payments").fetchone()[0]
        for k, row in enumerate(rows):
            conn.execute("INSERT INTO payments (payment_id, order_id, amount, paid_at, method, user_id) "
                         "VALUES (?, ?, ?, ?, 'Paid button', ?)",
                         (next_payment + k, row["order_id"], row["total_amount"], str(row["changed_at"])[:10],
                          row["changed_by"]))
        conn.execute("COMMIT")
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        raise
    return len(rows)


PAYMENT_METHODS = ("Cash", "Kaspi", "Bank transfer")

# VAT (НДС) in Kazakhstan: 16% from 1 January 2026 (the new Tax Code; it was 12% before). Our prices already
# include it, so the invoice writes "including VAT 16%: X" – X = total × 16 / 116.
VAT_RATE = 16


def vat_in(total):
    """The VAT inside a total that already includes it, rounded to tiyn: vat_in(116000) = 16000.0"""
    return round(float(total) * VAT_RATE / (100 + VAT_RATE), 2)


def is_vat_payer(conn, business_id):
    """True if the business pays VAT (BUSINESSES.vat_payer = 1). An old database without the column: False."""
    try:
        row = conn.execute("SELECT vat_payer FROM businesses WHERE business_id = ?", (business_id,)).fetchone()
    except Exception:                                # noqa: BLE001 – a database made before PURCHASES
        return False
    return bool(row and row[0])


def money_of(conn, order_id):
    """(paid, still owed) of one order. A cancelled order owes nothing."""
    row = conn.execute("SELECT o.total_amount, o.status, COALESCE(SUM(p.amount), 0) AS paid FROM orders o "
                       "LEFT JOIN payments p ON p.order_id = o.order_id WHERE o.order_id = ? "
                       "GROUP BY o.order_id, o.total_amount, o.status", (order_id,)).fetchone()
    if row is None:
        return 0, 0
    owed = 0 if row["status"] == "Cancelled" else row["total_amount"] - row["paid"]
    return row["paid"], owed


def add_payment(conn, order_id, amount, method, paid_at, user_id):
    """Save one payment (ONE transaction). The triggers of PAYMENTS refuse a cancelled order and a payment that is
    more than the order still owes: sqlite3.IntegrityError goes to the caller after a ROLLBACK."""
    conn.execute("BEGIN")
    try:
        payment_id = conn.execute("SELECT COALESCE(MAX(payment_id), 0) + 1 FROM payments").fetchone()[0]
        conn.execute("INSERT INTO payments (payment_id, order_id, amount, paid_at, method, user_id) "
                     "VALUES (?, ?, ?, ?, ?, ?)", (payment_id, order_id, amount, paid_at, method, user_id))
        conn.execute("COMMIT")
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        raise
    return payment_id


# Client debts of one business: Delivered orders that are not fully paid ("в долг"), one row per client
DEBTS_SQL = """SELECT c.client_id, c.full_name, c.company_name, c.phone,
       COUNT(*) AS orders, SUM(d.owed) AS owed, MIN(d.delivery_date) AS oldest
FROM (SELECT o.order_id, o.client_id, o.delivery_date,
             o.total_amount - COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.order_id = o.order_id), 0) AS owed
      FROM orders o WHERE o.status = 'Delivered') d
JOIN clients c ON c.client_id = d.client_id
WHERE d.owed > 0 AND c.business_id = ?
GROUP BY c.client_id, c.full_name, c.company_name, c.phone
ORDER BY owed DESC"""

# The orders behind one debt (for the reminder text and the client card)
DEBT_ORDERS_SQL = """SELECT o.order_id, o.delivery_date, o.total_amount,
       o.total_amount - COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.order_id = o.order_id), 0) AS owed
FROM orders o
WHERE o.client_id = ? AND o.status = 'Delivered'
  AND o.total_amount > COALESCE((SELECT SUM(p.amount) FROM payments p WHERE p.order_id = o.order_id), 0)
ORDER BY o.delivery_date"""


def debts(conn, biz, today=None):
    """Who owes the business how much: [{client_id, full_name, ..., owed, orders, days, order_ids}], biggest first.
    days = days since the oldest unpaid delivery."""
    from datetime import date
    today = today or date.today()
    result = []
    for row in conn.execute(DEBTS_SQL, (biz,)).fetchall():
        item = dict(row)
        item["order_ids"] = [r["order_id"] for r in conn.execute(DEBT_ORDERS_SQL, (row["client_id"],)).fetchall()]
        item["days"] = (today - date.fromisoformat(str(row["oldest"])[:10])).days
        result.append(item)
    return result


def business_id():
    """The business the logged-in person works in now (2.9). Every list of clients, products, orders and tasks
    shows only this business. Staff choose it with the switcher (features/business.py); a client belongs to
    the business of his CLIENTS row. Nobody logged in (demo mode, scripts) -> business 1."""
    try:
        from flask import has_request_context, session
    except ImportError:
        return 1
    if not has_request_context():
        return 1
    login = session.get("login") or {}
    return login.get("business_id") or session.get("business_id") or 1


# Functions called AFTER an order is saved (COMMIT): listener(order_id, old_status, new_status).
# features/mail.py adds one that e-mails the client. A listener must never break the order itself.
ORDER_LISTENERS = []


def order_saved(order_id, old_status, new_status):
    for listener in ORDER_LISTENERS:
        try:
            listener(order_id, old_status, new_status)
        except Exception:                            # noqa: BLE001 – an e-mail problem must not undo a saved order
            pass


def add_history(conn, order_id, old_status, new_status, changed_by):
    """One row in ORDER_STATUS_HISTORY. Call it inside the same transaction as the change itself."""
    history_id = conn.execute("SELECT COALESCE(MAX(history_id), 0) + 1 FROM order_status_history").fetchone()[0]
    conn.execute("INSERT INTO order_status_history VALUES (?, ?, ?, ?, ?, ?)",
                 (history_id, order_id, old_status, new_status, datetime.now().strftime("%Y-%m-%d %H:%M"), changed_by))


def change_order_status(conn, order_id, old_status, new_status, changed_by):
    """ONE transaction: the new status + a history row. "Cancelled" also puts the products back in stock;
    "Paid" records a payment of what is still owed (PAYMENTS).
    If a database rule fails, everything is undone (ROLLBACK) and the error goes to the caller."""
    conn.execute("BEGIN")
    try:
        conn.execute("UPDATE orders SET status = ? WHERE order_id = ?", (new_status, order_id))
        if new_status == "Paid":                     # "Paid" = the client paid everything: one payment for the rest
            row = conn.execute("SELECT o.total_amount - COALESCE((SELECT SUM(amount) FROM payments p "
                               "WHERE p.order_id = o.order_id), 0) FROM orders o WHERE o.order_id = ?",
                               (order_id,)).fetchone()
            if row and row[0] > 0:
                payment_id = conn.execute("SELECT COALESCE(MAX(payment_id), 0) + 1 FROM payments").fetchone()[0]
                conn.execute("INSERT INTO payments (payment_id, order_id, amount, paid_at, method, user_id) "
                             "VALUES (?, ?, ?, ?, 'Paid button', ?)",
                             (payment_id, order_id, row[0], datetime.now().strftime("%Y-%m-%d"), changed_by))
        if new_status == "Cancelled":
            lines = conn.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for line in lines:
                conn.execute("UPDATE products SET stock_quantity = stock_quantity + ? WHERE product_id = ?",
                             (line["quantity"], line["product_id"]))
        add_history(conn, order_id, old_status, new_status, changed_by)
        conn.execute("COMMIT")
    except sqlite3.IntegrityError:
        conn.execute("ROLLBACK")
        raise
    order_saved(order_id, old_status, new_status)


def create_order(conn, client_id, user_id, order_date, delivery_date, lines, changed_by):
    """Save one order in ONE transaction: ORDERS + ORDER_ITEMS + stock in PRODUCTS + ORDER_STATUS_HISTORY.
    lines = [(product_id, quantity), ...]; the price is the CURRENT price of the product.
    Returns (order_id, None), or (None, {"step": ..., "error": sqlite3.IntegrityError}) after a ROLLBACK.
    Stock and dates are NOT checked in Python: the database CHECK rules and triggers do it."""
    prices = {str(p["product_id"]): p["price"] for p in conn.execute("SELECT product_id, price FROM products")}
    lines = [(str(pid), qty) for pid, qty in lines]
    total = sum(prices.get(pid, 0) * qty for pid, qty in lines)
    step = "BEGIN"
    try:
        conn.execute("BEGIN")
        order_id = conn.execute("SELECT COALESCE(MAX(order_id), 0) + 1 FROM orders").fetchone()[0]

        step = "Step 1: INSERT INTO orders"
        conn.execute("INSERT INTO orders (order_id, client_id, user_id, order_date, delivery_date, status, total_amount) "
                     "VALUES (?, ?, ?, ?, ?, 'New', ?)", (order_id, client_id, user_id, order_date, delivery_date, total))

        for pid, qty in lines:
            step = f"Step 2: INSERT INTO order_items (product_id = {pid})"
            item_id = conn.execute("SELECT COALESCE(MAX(order_item_id), 0) + 1 FROM order_items").fetchone()[0]
            conn.execute("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", (item_id, order_id, pid, qty, prices.get(pid)))

        for pid, qty in lines:
            step = f"Step 3: UPDATE products SET stock_quantity = stock_quantity - {qty} WHERE product_id = {pid}"
            conn.execute("UPDATE products SET stock_quantity = stock_quantity - ? WHERE product_id = ?", (qty, pid))

        step = "Step 4: INSERT INTO order_status_history (order created, status New)"
        add_history(conn, order_id, None, "New", changed_by)

        conn.execute("COMMIT")                       # all steps worked -> save everything
        order_saved(order_id, None, "New")
        return order_id, None
    except sqlite3.IntegrityError as error:
        conn.execute("ROLLBACK")                     # one step failed -> undo everything
        return None, {"step": step, "error": error}


def check_digit(first12):
    """The 13th digit of an EAN-13 barcode: digits are weighted 1, 3, 1, 3, ... and the total is rounded up to 10."""
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(first12))
    return str((10 - total % 10) % 10)


def ean13_ok(code):
    """True if code is 13 digits and its last digit is right (a typo in one digit is almost always caught)."""
    return len(code) == 13 and code.isdigit() and code[-1] == check_digit(code[:12])


def new_barcode(product_id):
    """Our own shop barcode for a new product: 200 + product id in 9 digits + check digit (product 5 -> 2000000000053).
    EAN codes starting with 2 are reserved for use inside one shop, so they never clash with a supplier code."""
    first12 = f"200{product_id:09d}"
    return first12 + check_digit(first12)

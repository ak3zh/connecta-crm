"""Database helpers for Connecta CRM.

connect()          - normal connection (foreign keys ON)
connect_readonly() - read-only connection for the live SQL box
reset_db()         - delete connecta.db and rebuild it from connecta_crm.sql
add_history(), change_order_status() - order status rules used by app.py and by features
create_order()                     - save a new order in ONE transaction (New order page, Repeat order)
ean13_ok(), new_barcode()           - EAN-13 barcodes of products
"""
import os
import sqlite3
from datetime import datetime
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
SQL_FILE = os.path.join(HERE, "connecta_crm.sql")   # source of truth: schema + sample data
DB_PATH = os.path.join(HERE, "connecta.db")         # tests change this to a temp file


def connect():
    """Open the database. isolation_level=None means WE write BEGIN / COMMIT / ROLLBACK."""
    conn = sqlite3.connect(DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row                   # rows can be read like dicts: row["phone"]
    conn.execute("PRAGMA foreign_keys = ON;")        # SQLite has foreign keys OFF by default
    return conn


def connect_readonly():
    """Open the database in read-only mode (file:connecta.db?mode=ro). Any write fails."""
    uri = "file:" + quote(DB_PATH) + "?mode=ro"     # quote() makes spaces in the path safe
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def reset_db():
    """Rebuild connecta.db from connecta_crm.sql (all demo changes are lost)."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    with open(SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    conn = connect()
    conn.executescript(script)
    conn.close()


def ensure_db():
    """Create connecta.db if it does not exist yet, or rebuild it if it was made from an OLD connecta_crm.sql
    (the newest parts: password resets 2.5, the account archive 2.6, the report views 2.7)."""
    if os.path.exists(DB_PATH):
        conn = connect()
        is_new = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name IN "
                              "('password_resets', 'archive_cleanup_users', 'v_client_sales')").fetchone()[0] == 3
        conn.close()
        if is_new:
            return
    reset_db()


def add_history(conn, order_id, old_status, new_status, changed_by):
    """One row in ORDER_STATUS_HISTORY. Call it inside the same transaction as the change itself."""
    history_id = conn.execute("SELECT COALESCE(MAX(history_id), 0) + 1 FROM order_status_history").fetchone()[0]
    conn.execute("INSERT INTO order_status_history VALUES (?, ?, ?, ?, ?, ?)",
                 (history_id, order_id, old_status, new_status, datetime.now().strftime("%Y-%m-%d %H:%M"), changed_by))


def change_order_status(conn, order_id, old_status, new_status, changed_by):
    """ONE transaction: the new status + a history row. "Cancelled" also puts the products back in stock.
    If a database rule fails, everything is undone (ROLLBACK) and the error goes to the caller."""
    conn.execute("BEGIN")
    try:
        conn.execute("UPDATE orders SET status = ? WHERE order_id = ?", (new_status, order_id))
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

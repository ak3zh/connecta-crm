"""Connecta CRM - local demo app for BIS Task 9.

Run with ./run.sh and open http://127.0.0.1:5000
All routes (pages) are in this file. Database helpers are in db.py.
"""
import importlib
import os
import pkgutil
import secrets
import sqlite3
from datetime import date, timedelta

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from markupsafe import Markup

import db
import features
import kz

app = Flask(__name__)
# Signs the session cookie (login + flash messages). On a server: SECRET_KEY in .env (a long random text,
# never in git) – then a restart of the server does not log everybody out. Without it: a new random key
# at every start (nobody can fake a login cookie; a restart = everybody is logged out).
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
# The login cookie: not readable by JavaScript, not sent by other sites' forms (Lax),
# and only over https when the site runs on https (SITE_URL=https://... in .env).
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("SITE_URL", "").startswith("https://"))
# Real site: every page needs a login (features/access.py). For a class demo without login: DEMO_MODE=1 bash run.sh
app.config["DEMO_MODE"] = os.environ.get("DEMO_MODE") == "1"
# The site on the internet (SITE_URL=https://...): the owner changed the sample passwords there,
# so the login pages do not show the hint "demo1234" (only a local copy shows it).
app.config["PUBLIC_SITE"] = os.environ.get("SITE_URL", "").startswith("https://")

# ---------- small helpers ----------

@app.template_filter("money")
def money(value):
    """126000 -> '126,000 ₸'"""
    return "" if value is None else f"{value:,.0f} ₸"


@app.template_filter("phone")
def phone(value):
    """'+77010000001' -> '+7 701 000 00 01' (Kazakh format, only for showing; the database keeps +77010000001)"""
    value = value or ""
    if len(value) == 12 and value.startswith("+7"):
        return f"{value[:2]} {value[2:5]} {value[5:8]} {value[8:10]} {value[10:]}"
    return value


def next_id(conn, table, column):
    """Next primary key = MAX + 1 (table/column names are fixed in our code, not user input)."""
    return conn.execute(f"SELECT COALESCE(MAX({column}), 0) + 1 FROM {table}").fetchone()[0]


def who_is_working():
    """user_id of the logged-in staff member, or None (demo mode / a client). Login: features/login.py"""
    login = session.get("login")
    return login["id"] if login and login["kind"] == "user" else None




def empty_to_null(value):
    """An empty form field becomes NULL, so the NOT NULL rule in the database can reject it."""
    value = (value or "").strip()
    return value or None


# Turn an SQLite error message into a simple sentence: which rule failed.
# Order matters: "unit_price > 0" must be checked before "price > 0".
RULES = [
    ("stock_quantity >= 0", "CHECK rule: not enough products in stock (stock_quantity >= 0)."),
    ("delivery_date >= order_date", "CHECK rule: delivery date cannot be earlier than order date."),
    ("total_amount > 0", "CHECK rule: total_amount must be greater than 0 "
                         "(choose at least one product with quantity above 0)."),
    ("unit_price > 0", "CHECK rule: unit_price must be greater than 0."),
    ("quantity > 0", "CHECK rule: quantity must be greater than 0."),
    ("price > 0", "CHECK rule: price must be greater than 0."),
    ("status IN", "CHECK rule: status can only be one of the allowed values."),
    ("phone GLOB", "CHECK rule: phone must look like +7XXXXXXXXXX (+7 and 10 digits)."),
    ("email LIKE", "CHECK rule: email must look like name@domain.kz."),
    ("UNIQUE constraint failed: clients.phone", "UNIQUE rule: a client with this phone already exists."),
    ("UNIQUE constraint failed: products.barcode", "UNIQUE rule: this barcode already belongs to another product."),
    ("length(barcode) = 13", "CHECK rule: a barcode must be exactly 13 digits."),
    ("client is deleted", "Soft delete rule: this client is deleted. Restore the client first (DB check page)."),
    ("task order", "Task order rule (TRIGGER): the tasks must be done one after another."),
    ("product belongs to another business", "Business rule (TRIGGER): this product is sold by another business."),
    ("does not work in the business", "Business rule (TRIGGER): this manager does not work in the business of the client."),
    ("supplier works with another business", "Business rule (TRIGGER): this supplier works with another business."),
    ("cost_price", "CHECK rule: the cost price must be more than 0."),
    ("lead_days", "CHECK rule: days to deliver must be from 1 to 60."),
    ("payment rule: the order is cancelled", "Payment rule (TRIGGER): a cancelled order takes no payments."),
    ("payment rule: more than the order still owes",
     "Payment rule (TRIGGER): a payment cannot be more than the order still owes."),
    ("amount > 0", "CHECK rule: a payment must be more than 0."),
    ("method IN", "CHECK rule: payment method can only be Cash, Kaspi or Bank transfer."),
    ("FOREIGN KEY", "FOREIGN KEY rule: the linked row does not exist (no orphan records)."),
    ("UNIQUE", "PRIMARY KEY / UNIQUE rule: this value already exists."),
]


def explain(error):
    message = str(error)
    if message.startswith("NOT NULL"):                 # e.g. "NOT NULL constraint failed: clients.phone"
        return f"NOT NULL rule: {message.split(': ')[-1]} is required (the field is empty)."
    for text, rule in RULES:
        if text in message:
            return rule
    return "Database rule failed."


# ---------- 1. Home ----------

# 2.9: only the chosen business (? = db.business_id()). Orders and tasks belong to the business of their client.
OPEN_TASKS_SQL = """SELECT t.title, t.due_time, t.status, c.full_name, c.phone
FROM tasks t JOIN clients c ON t.client_id = c.client_id
WHERE t.status <> 'Done' AND c.business_id = ?
ORDER BY t.due_time;"""

# For the small chart on the home page
STATUS_SQL = """SELECT o.status, COUNT(*) AS orders, SUM(o.total_amount) AS revenue
FROM orders o JOIN clients c ON c.client_id = o.client_id
WHERE c.business_id = ?
GROUP BY o.status ORDER BY revenue DESC;"""

# Managers of the chosen business (BUSINESS_MEMBERS), for the New order form
MANAGERS_SQL = """SELECT u.user_id, u.full_name FROM users u
JOIN business_members m ON m.user_id = u.user_id
WHERE m.business_id = ? AND m.role = 'Manager' ORDER BY u.user_id"""

# "Who to call today": every order date of the active clients of the business (cancelled orders are not counted)
RHYTHM_SQL = """SELECT c.client_id, c.full_name, c.company_name, c.phone, o.order_date
FROM orders o JOIN clients c ON c.client_id = o.client_id
WHERE c.business_id = ? AND c.deleted_at IS NULL AND o.status <> 'Cancelled'
ORDER BY c.client_id, o.order_date"""


def clients_to_call(conn, biz, today=None, limit=6):
    """Clients who order regularly but are late now. For every client with 2 or more orders:
    usual gap = (last order - first order) / (orders - 1) days. A client is late when the days since the last
    order are 1.25 times the usual gap and at least 3 days more. The most late (by that ratio) come first."""
    today = today or date.today()
    by_client = {}
    for row in conn.execute(RHYTHM_SQL, (biz,)).fetchall():
        by_client.setdefault(row["client_id"], [row, []])[1].append(date.fromisoformat(str(row["order_date"])[:10]))
    late = []
    for row, dates in by_client.values():
        if len(dates) < 2:
            continue
        usual = max(1, round((dates[-1] - dates[0]).days / (len(dates) - 1)))
        since = (today - dates[-1]).days
        if since >= usual * 1.25 and since - usual >= 3:
            late.append({"client_id": row["client_id"], "name": row["full_name"], "company": row["company_name"],
                         "phone": row["phone"], "orders": len(dates), "usual": usual, "since": since,
                         "last": dates[-1].isoformat(), "ratio": since / usual})
    late.sort(key=lambda c: c["ratio"], reverse=True)
    return late[:limit]


def business_name(conn, biz):
    row = conn.execute("SELECT name FROM businesses WHERE business_id = ?", (biz,)).fetchone()
    return row["name"] if row else ""


TEAM = ["Akezhan Bekov", "Zhengilmes Aslanbek", "Bekberdiuly Almas",
        "Zhumash Assylbek", "Kozlov Danil", "Jamalov Dias"]
app.jinja_env.globals["TEAM"] = TEAM            # shown at the top of the "Team" menu (base.html)


@app.route("/")
def home():
    conn = db.connect()
    biz = db.business_id()
    counts = {
        "Clients": conn.execute("SELECT COUNT(*) FROM clients WHERE deleted_at IS NULL AND business_id = ?",
                                (biz,)).fetchone()[0],
        "Products": conn.execute("SELECT COUNT(*) FROM products WHERE business_id = ?", (biz,)).fetchone()[0],
        "Orders": conn.execute("SELECT COUNT(*) FROM orders o JOIN clients c ON c.client_id = o.client_id "
                               "WHERE c.business_id = ?", (biz,)).fetchone()[0],
        "Open tasks": conn.execute("SELECT COUNT(*) FROM tasks t JOIN clients c ON c.client_id = t.client_id "
                                   "WHERE t.status <> 'Done' AND c.business_id = ?", (biz,)).fetchone()[0],
    }
    tasks = conn.execute(OPEN_TASKS_SQL, (biz,)).fetchall()
    by_status = conn.execute(STATUS_SQL, (biz,)).fetchall()
    to_call = clients_to_call(conn, biz)
    seller = business_name(conn, biz)
    conn.close()
    for c in to_call:                                # ready WhatsApp texts: Russian and Kazakh
        c["wa"] = {lang: kz.wa_link(c["phone"], kz.call_message(lang, c["name"], seller)) for lang in ("ru", "kk")}
    biggest = max([row["revenue"] for row in by_status] or [1])        # the longest bar = 100%
    return render_template("home.html", counts=counts, tasks=tasks, by_status=by_status, biggest=biggest,
                           to_call=to_call)


# ---------- 2. New order (THE MAIN ACTION) ----------

def save_order(conn, form, lines):
    """Save one order in ONE transaction. Returns (order_id, None) or (None, error_info).

    We do NOT check stock or dates in Python: the database CHECK rules do it.
    """
    try:
        lines = [(pid, int(qty)) for pid, qty in lines]   # quantity must be a whole number
    except ValueError:
        return None, {"step": "Reading the form", "rule": "Quantity must be a whole number.", "sqlite": None}
    # The 4 steps (ORDERS, ORDER_ITEMS, stock, history) are in db.create_order – also used by "Repeat order"
    order_id, failed = db.create_order(conn, empty_to_null(form.get("client_id")), empty_to_null(form.get("user_id")),
                                       empty_to_null(form.get("order_date")), empty_to_null(form.get("delivery_date")),
                                       lines, who_is_working())
    if failed:
        return None, {"step": failed["step"], "rule": explain(failed["error"]), "sqlite": str(failed["error"])}
    return order_id, None


@app.route("/orders/new", methods=["GET", "POST"])
def new_order():
    conn = db.connect()
    today = date.today()
    form = {"client_id": "", "user_id": "", "order_date": today.isoformat(),
            "delivery_date": (today + timedelta(days=2)).isoformat()}
    lines = [("", "1")]
    error = None
    if request.args.get("client_id", "").isdigit():  # "New order for this client" (client card, features/flow.py)
        form["client_id"] = request.args["client_id"]

    if request.method == "POST":
        form = request.form.to_dict()
        # product lines come as two lists; skip lines without a product
        lines = [(pid, qty) for pid, qty in zip(request.form.getlist("product_id"),
                                                request.form.getlist("quantity")) if pid]
        order_id, error = save_order(conn, form, lines)
        if order_id:
            conn.close()
            flash(f"Order {order_id} saved: 1 row in ORDERS, {len(lines)} row(s) in ORDER_ITEMS, "
                  f"stock updated in PRODUCTS, 1 row in ORDER_STATUS_HISTORY (COMMIT).", "ok")
            return redirect(url_for("order_page", order_id=order_id))
        lines = lines or [("", "1")]

    # deleted clients (soft delete) are not offered; the database would reject them anyway (trigger)
    # 2.9: only the clients, managers and products of the chosen business
    biz = db.business_id()
    clients = conn.execute("SELECT client_id, full_name, company_name FROM clients "
                           "WHERE deleted_at IS NULL AND business_id = ? ORDER BY client_id", (biz,)).fetchall()
    managers = conn.execute(MANAGERS_SQL, (biz,)).fetchall()
    products = conn.execute("SELECT * FROM products WHERE business_id = ? ORDER BY product_id", (biz,)).fetchall()
    conn.close()
    return render_template("new_order.html", clients=clients, managers=managers, products=products,
                           form=form, lines=lines, error=error)


# ---------- 3. Orders ----------

@app.route("/orders")
def orders():
    conn = db.connect()
    rows = conn.execute("""
        SELECT o.order_id, o.order_date, c.full_name AS client, u.full_name AS manager,
               o.status, o.total_amount
        FROM orders o
        JOIN clients c ON o.client_id = c.client_id
        JOIN users u   ON o.user_id = u.user_id
        WHERE c.business_id = ?
        ORDER BY o.order_id DESC""", (db.business_id(),)).fetchall()
    conn.close()
    return render_template("orders.html", orders=rows)


LINES_SQL = """SELECT oi.order_item_id, p.product_name, oi.quantity, oi.unit_price,
       oi.quantity * oi.unit_price AS line_total
FROM order_items oi JOIN products p ON oi.product_id = p.product_id
WHERE oi.order_id = ?;"""


@app.route("/orders/<int:order_id>")
def order_page(order_id):
    conn = db.connect()
    order = conn.execute("""
        SELECT o.*, c.full_name AS client, c.phone, c.company_name, u.full_name AS manager
        FROM orders o
        JOIN clients c ON o.client_id = c.client_id
        JOIN users u   ON o.user_id = u.user_id
        WHERE o.order_id = ? AND c.business_id = ?""", (order_id, db.business_id())).fetchone()
    if order is None:                                # no such order, or it belongs to another business
        conn.close()
        abort(404)
    lines = conn.execute(LINES_SQL, (order_id,)).fetchall()
    history = conn.execute(HISTORY_SQL, (order_id,)).fetchall()
    seller = business_name(conn, db.business_id())
    payments = conn.execute(PAYMENTS_SQL, (order_id,)).fetchall()
    paid, owed = db.money_of(conn, order_id)
    vat = db.vat_in(order["total_amount"]) if db.is_vat_payer(conn, db.business_id()) else None
    conn.close()
    # Made for Kazakhstan (kz.py): WhatsApp texts in Russian and Kazakh, the sum in words, a demo Kaspi QR
    messages = {lang: kz.wa_link(order["phone"], kz.order_message(lang, order["status"], order["client"], order_id,
                                                                   order["total_amount"], order["delivery_date"], seller))
                for lang in ("ru", "kk")}
    words = {lang: kz.amount_in_words(order["total_amount"], lang) for lang in ("ru", "kk")}
    qr = Markup(kz.qr_svg(kz.kaspi_demo_text(seller, order_id, order["total_amount"]), module=3))
    # A payment can be added while the order is New (prepayment) or Delivered (a debt); Paid = paid in full
    can_pay = order["status"] in ("New", "Delivered") and owed > 0
    return render_template("order.html", order=order, lines=lines, history=history,
                           next_status=NEXT_STATUS[order["status"]], messages=messages, words=words, qr=qr,
                           payments=payments, paid=paid, owed=owed, can_pay=can_pay, methods=db.PAYMENT_METHODS,
                           vat=vat, vat_rate=db.VAT_RATE,
                           today=date.today().isoformat())


# Payments of one order (client debts); LEFT JOIN: user_id NULL = demo mode
PAYMENTS_SQL = """SELECT p.payment_id, p.amount, p.paid_at, p.method, u.full_name AS recorded_by
FROM payments p LEFT JOIN users u ON p.user_id = u.user_id
WHERE p.order_id = ?
ORDER BY p.paid_at, p.payment_id;"""

# LEFT JOIN: a row with changed_by = NULL (demo mode) is still shown
HISTORY_SQL = """SELECT h.changed_at, h.old_status, h.new_status, u.full_name AS changed_by
FROM order_status_history h LEFT JOIN users u ON h.changed_by = u.user_id
WHERE h.order_id = ?
ORDER BY h.history_id;"""


# Order life: New -> Paid -> Delivered. New or Paid can also be Cancelled.
# New -> Delivered = delivered ON CREDIT ("в долг"): the client pays later, in parts (PAYMENTS, Client debts page).
# Delivered and Cancelled are final: no buttons.
NEXT_STATUS = {"New": ["Paid", "Delivered", "Cancelled"], "Paid": ["Delivered", "Cancelled"],
               "Delivered": [], "Cancelled": []}


@app.route("/orders/<int:order_id>/status", methods=["POST"])
def change_status(order_id):
    new_status = request.form.get("status", "")
    conn = db.connect()
    row = conn.execute("SELECT o.status FROM orders o JOIN clients c ON c.client_id = o.client_id "
                       "WHERE o.order_id = ? AND c.business_id = ?", (order_id, db.business_id())).fetchone()
    if row is None:
        conn.close()
        abort(404)

    if new_status in NEXT_STATUS and new_status not in NEXT_STATUS[row["status"]]:
        # A known status, but the wrong step (for example Delivered -> New): our business rule says no
        flash(f"Not allowed: an order cannot go from {row['status']} to {new_status}.", "error")
    else:
        try:
            # New status + history row (+ products back in stock for Cancelled) in one transaction.
            # An unknown status (for example 'Lost') is rejected by the CHECK rule in the database.
            db.change_order_status(conn, order_id, row["status"], new_status, who_is_working())
            extra = {"Cancelled": "; products returned to stock", "Paid": "; the rest is recorded as paid"}
            on_credit = row["status"] == "New" and new_status == "Delivered"
            flash(f"Order {order_id}: status changed from {row['status']} to {new_status} "
                  f"(UPDATE orders + 1 row in ORDER_STATUS_HISTORY{extra.get(new_status, '')})."
                  + (" Delivered on credit: the client owes the whole sum (Client debts)." if on_credit else ""), "ok")
        except sqlite3.IntegrityError as error:
            flash(f"{explain(error)} Nothing was changed (ROLLBACK).", "error")
    conn.close()
    return redirect(url_for("order_page", order_id=order_id))


def parse_amount(text):
    """'15 000' or '15000.50' -> 15000.5; anything else -> None."""
    try:
        value = float((text or "").replace(" ", "").replace("\u00a0", "").replace(",", "."))
    except ValueError:
        return None
    return round(value, 2)


@app.route("/orders/<int:order_id>/payments", methods=["POST"])
def add_payment(order_id):
    """Client debts: record a payment (cash, Kaspi, bank transfer). The database triggers check the rules."""
    conn = db.connect()
    row = conn.execute("SELECT o.status FROM orders o JOIN clients c ON c.client_id = o.client_id "
                       "WHERE o.order_id = ? AND c.business_id = ?", (order_id, db.business_id())).fetchone()
    if row is None:
        conn.close()
        abort(404)
    amount = parse_amount(request.form.get("amount"))
    method = request.form.get("method", "")
    paid_at = request.form.get("paid_at") or date.today().isoformat()
    try:
        date.fromisoformat(paid_at)
    except ValueError:
        paid_at = None
    if amount is None or paid_at is None:
        flash("Write the amount as a number (for example 15000) and a date. Nothing was saved.", "error")
    elif row["status"] == "Paid":
        flash("This order is already paid in full.", "error")
    elif method not in db.PAYMENT_METHODS:
        flash("CHECK rule: payment method can only be Cash, Kaspi or Bank transfer. Nothing was saved.", "error")
    else:
        try:
            db.add_payment(conn, order_id, amount, method, paid_at, who_is_working())
            paid, owed = db.money_of(conn, order_id)
            flash(f"Order {order_id}: payment {kz.money(amount)} ({method}) saved. "
                  + (f"Still owed: {kz.money(owed)}." if owed > 0 else "The order is paid in full."), "ok")
        except sqlite3.IntegrityError as error:
            flash(f"{explain(error)} Nothing was saved (ROLLBACK).", "error")
    conn.close()
    return redirect(url_for("order_page", order_id=order_id) + "#payments")


@app.route("/debts")
def debts():
    """Client debts: who got the goods but has not paid everything yet, with a WhatsApp reminder in RU / KZ."""
    conn = db.connect()
    biz = db.business_id()
    rows = db.debts(conn, biz)
    seller = business_name(conn, biz)
    conn.close()
    for r in rows:
        r["wa"] = {lang: kz.wa_link(r["phone"], kz.debt_message(lang, r["full_name"], r["owed"], r["order_ids"], seller))
                   for lang in ("ru", "kk")}
    total = sum(r["owed"] for r in rows)
    return render_template("debts.html", debts=rows, total=total)


# ---------- 5. Database ----------

# Text from our Word file (section 2). PK and FK columns are read live from the database.
PLAN = [
    ("businesses", "The businesses in the CRM: one person can own or work in several (2.9)", "name, created_at",
     "name required, not empty; clients and products point to it (business_id); ON DELETE RESTRICT"),
    ("business_members", "Who works in which business and with which role (M:N of USERS and BUSINESSES)",
     "business_id, user_id, role",
     "PRIMARY KEY (business_id, user_id); role only Admin / Manager / Warehouse; "
     "TRIGGERS: a business keeps at least one Admin; a person with clients cannot leave"),
    ("users", "Owner, managers and warehouse staff who work in the CRM", "full_name, email, role, password_hash",
     "INTEGER id; email VARCHAR(100) required, UNIQUE, format name@domain; "
     "role only Admin / Manager / Warehouse / User; password_hash required (never the password itself)"),
    ("clients", "Each client stored once", "full_name, phone, company_name, bin, created_at, password_hash, business_id",
     "phone VARCHAR(12) required, UNIQUE, CHECK format +7XXXXXXXXXX; company_name may be NULL; "
     "bin (BIN / IIN) may be NULL, else CHECK: 12 digits with a correct check digit; "
     "password_hash NULL = no online account; deleted_at NULL = active, a date = soft deleted (can be restored); "
     "a hard DELETE is blocked while it has orders or tasks (ON DELETE RESTRICT)"),
    ("products", "What the business sells", "product_name, price, stock_quantity, barcode, business_id",
     "price DECIMAL(10,2) > 0; stock_quantity INTEGER ≥ 0; "
     "barcode VARCHAR(13) required, UNIQUE, exactly 13 digits (EAN-13)"),
    ("orders", "Every order of a client", "order_date, delivery_date, status, total_amount",
     "delivery_date ≥ order_date; status only New / Paid / Delivered / Cancelled; total_amount DECIMAL(10,2) > 0"),
    ("order_items", "Bridge table: products inside each order (M:N)", "quantity, unit_price",
     "quantity INTEGER > 0; unit_price DECIMAL(10,2) > 0; valid FK required"),
    ("payments", "Money received for an order, also in parts (client debts)", "amount, paid_at, method",
     "amount DECIMAL(10,2) > 0; method only Cash / Kaspi / Bank transfer / Paid button; user_id NULL = demo mode; "
     "TRIGGERS: no payment for a cancelled order; all payments of an order ≤ its total_amount; "
     "owed = total_amount − SUM(amount), a Delivered order with owed > 0 = a debt"),
    ("order_status_history", "Every status change of an order: from what, to what, when, who",
     "old_status, new_status, changed_at, changed_by",
     "old_status NULL = order created; both statuses only New / Paid / Delivered / Cancelled; "
     "old_status <> new_status; changed_by NULL = demo mode"),
    ("tasks", "Follow-up calls and reminders", "title, due_time, status",
     "title VARCHAR(150) required; due_time TIMESTAMP; status only Open / Done / Overdue"),
    ("task_dependencies", "Order of tasks: which task waits for which (M:N of TASKS with itself)",
     "task_id, depends_on_task_id",
     "both FK to TASKS; PRIMARY KEY (task_id, depends_on_task_id) = a link only once; task_id <> depends_on_task_id; "
     "TRIGGERS: a task can be Done only after the tasks it waits for; no circles; reopen keeps the order"),
    ("password_resets", "One-time links to reset a forgotten password (sent by e-mail)",
     "token_hash, created_at, expires_at, used_at",
     "user_id FK to USERS; token_hash = SHA-256 of the link, required, UNIQUE, exactly 64 characters "
     "(the link itself is never saved); expires_at > created_at (30 minutes); used_at NULL = still usable"),
    ("account_archive", "Archived clients and employees (the Admin can restore them)",
     "kind, account_id, version, deleted_at, deleted_by, reason",
     "PRIMARY KEY (kind, account_id); kind only client / employee; no FOREIGN KEY on purpose "
     "(kind + account_id point to CLIENTS or USERS); TRIGGERS: the last active Admin always stays"),
    ("audit_log", "History: who did what and when (actions, errors, denied pages, bans)",
     "created_at, actor_role, actor_id, action, result, category, http_status, detail",
     "result: OK / Error / DB rejected / Login failed / Not found / Denied / Banned / Server error; "
     "category: Orders / Clients / Tasks / Warehouse / Login / Database / Security / Other; "
     "no FOREIGN KEY on purpose, so the history stays after a delete"),
]

RELATIONSHIPS = [
    ("USERS", "M : N", "BUSINESSES", "via BUSINESS_MEMBERS: one login works in several businesses with a role in each"),
    ("BUSINESSES", "1 : M", "CLIENTS", "every client belongs to one business (clients.business_id)"),
    ("BUSINESSES", "1 : M", "PRODUCTS", "every product is sold by one business (products.business_id)"),
    ("USERS", "1 : M", "CLIENTS", "one manager manages many clients (clients.assigned_user_id)"),
    ("USERS", "1 : M", "ORDERS", "one manager creates many orders (orders.user_id)"),
    ("CLIENTS", "1 : M", "ORDERS", "one client can make many orders (orders.client_id)"),
    ("ORDERS", "M : N", "PRODUCTS", "via the bridge table ORDER_ITEMS (order_id + product_id)"),
    ("CLIENTS", "1 : M", "TASKS", "one client can have many tasks (tasks.client_id)"),
    ("USERS", "1 : M", "TASKS", "one manager can have many tasks (tasks.user_id)"),
    ("ORDERS", "1 : M", "PAYMENTS", "one order can be paid in several parts (payments.order_id)"),
    ("ORDERS", "1 : M", "ORDER_STATUS_HISTORY", "one order has many status changes (order_status_history.order_id)"),
    ("USERS", "1 : M", "ORDER_STATUS_HISTORY", "one user can change many statuses (order_status_history.changed_by)"),
    ("TASKS", "M : N", "TASKS", "via TASK_DEPENDENCIES: a task can wait for several tasks and be waited for by several"),
    ("USERS", "1 : M", "PASSWORD_RESETS", "one user can ask for many reset links (password_resets.user_id)"),
]


@app.route("/database")
def database():
    conn = db.connect()
    plan = []
    for name, purpose, fields, rules in PLAN:
        pk = [c["name"] for c in conn.execute(f"PRAGMA table_info({name})") if c["pk"]]
        fks = [f'{fk["from"]} → {fk["table"].upper()}' for fk in conn.execute(f"PRAGMA foreign_key_list({name})")]
        plan.append({"table": name.upper(), "purpose": purpose, "fields": fields,
                     "pk": ", ".join(pk), "fk": ", ".join(reversed(fks)) or "–", "rules": rules})
    conn.close()
    return render_template("database.html", plan=plan, relationships=RELATIONSHIPS)


# ---------- 6. SQL ----------

VIP_SQL = "SELECT order_id, client_id, total_amount FROM orders WHERE total_amount > 100000;"
VIP_JOIN_SQL = """SELECT o.order_id, o.client_id, c.full_name, c.company_name, o.total_amount
FROM orders o JOIN clients c ON o.client_id = c.client_id
WHERE o.total_amount > 100000;"""


def run_select(sql):
    """Run ONE read-only query. Returns {"columns", "rows", "error"}."""
    sql = (sql or "").strip()
    if not sql.upper().startswith("SELECT"):
        return {"columns": [], "rows": [], "error": "Refused: only SELECT queries are allowed here (read-only)."}
    conn = db.connect_readonly()          # even if something slips through, the file is read-only
    try:
        cursor = conn.execute(sql)        # sqlite3 runs only one statement at a time
        return {"columns": [d[0] for d in cursor.description], "rows": cursor.fetchall(), "error": None}
    except (sqlite3.Error, sqlite3.Warning) as error:
        return {"columns": [], "rows": [], "error": f"SQLite error: {error}"}
    finally:
        conn.close()


@app.route("/sql")
def sql_page():
    return render_template("sql.html", vip_sql=VIP_SQL, vip=run_select(VIP_SQL),
                           vip_join_sql=VIP_JOIN_SQL, vip_join=run_select(VIP_JOIN_SQL))


# ---------- 7. Rule tests ----------

# Each test is bad SQL that the database must reject.
# {order_id}, {item_id}, {product_id}, {client_id} = next free id, so only the tested rule can fail.
RULE_TESTS = [
    {"key": "pk", "title": "Duplicate primary key", "rule": "PRIMARY KEY (UNIQUE)",
     "idea": "Order 5001 already exists. We insert order 5001 again.",
     "sql": ["INSERT INTO orders VALUES (5001, 101, 2, '2026-10-29', '2026-10-30', 'New', 12500);"]},
    {"key": "fk", "title": "Orphan record", "rule": "FOREIGN KEY",
     "idea": "Client 777 does not exist. An order for this client must be rejected.",
     "sql": ["INSERT INTO orders VALUES ({order_id}, 777, 2, '2026-10-29', '2026-10-30', 'New', 12500);"]},
    {"key": "dates", "title": "Delivery date before order date", "rule": "CHECK (delivery_date >= order_date)",
     "idea": "Order on 29 October, delivery on 20 October – impossible.",
     "sql": ["INSERT INTO orders VALUES ({order_id}, 101, 2, '2026-10-29', '2026-10-20', 'New', 12500);"]},
    {"key": "price", "ready": False, "title": "Product with price 0", "rule": "CHECK (price > 0)",
     "idea": "A product cannot cost 0 or less.",
     "sql": ["INSERT INTO products (product_id, product_name, price, stock_quantity, barcode) "
             "VALUES ({product_id}, 'Free sample', 0, 10, '2000000001005');"]},
    {"key": "phone", "ready": False, "title": "Duplicate client phone", "rule": "UNIQUE (phone)",
     "idea": "Phone +77010000001 already belongs to Aru Flowers.",
     "sql": ["INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
             "VALUES ({client_id}, 'Aru Flowers copy', '+77010000001', 2, '2026-10-29');"]},
    {"key": "bin", "title": "Wrong BIN of a company", "rule": "CHECK (BIN / IIN check digit)",
     "idea": "Aru Flowers LLP has BIN 180340012346. The same number with the last digit 7 is not a real BIN.",
     "sql": ["UPDATE clients SET bin = '180340012347' WHERE client_id = 101;"]},
    {"key": "pay", "title": "Payment bigger than the debt", "rule": "TRIGGER (payments ≤ total_amount)",
     "idea": "Order 5001 (28 000 ₸) is already paid in full. One more payment of 1 000 ₸ would be too much.",
     "sql": ["INSERT INTO payments (payment_id, order_id, amount, paid_at, method) "
             "VALUES ({payment_id}, 5001, 1000, '2026-12-01', 'Cash');"]},
    {"key": "supplier", "title": "Supplier of another business", "rule": "TRIGGER (supplier of the same business)",
     "idea": "Paper World Almaty (supplier 4) brings paper to the print house. Roses of the wholesale shop cannot get it.",
     "sql": ["UPDATE products SET supplier_id = 4 WHERE product_id = 1;"]},
    {"key": "stock", "ready": False, "title": "Transaction with not enough stock", "rule": "CHECK (stock_quantity >= 0) + ROLLBACK",
     "idea": "Order 10 × Gift box, but stock is only 8 (sample data). Step 3 fails, so steps 1–2 are undone too.",
     "sql": ["INSERT INTO orders VALUES ({order_id}, 101, 2, '2026-10-29', '2026-10-30', 'New', 30000);",
             "INSERT INTO order_items VALUES ({item_id}, {order_id}, 2, 10, 3000);",
             "UPDATE products SET stock_quantity = stock_quantity - 10 WHERE product_id = 2;"]},
]


def gift_box_stock(conn):
    return conn.execute("SELECT stock_quantity FROM products WHERE product_id = 2").fetchone()[0]


def free_ids(conn):
    """Next free id in each table, used in the test SQL instead of {order_id} etc."""
    return {"order_id": next_id(conn, "orders", "order_id"), "item_id": next_id(conn, "order_items", "order_item_id"),
            "product_id": next_id(conn, "products", "product_id"), "client_id": next_id(conn, "clients", "client_id"),
            "payment_id": next_id(conn, "payments", "payment_id")}


def run_rule_test(test):
    """Run the bad SQL inside a transaction, catch the error, then ROLLBACK."""
    conn = db.connect()
    ids = free_ids(conn)
    statements = [sql.format(**ids) for sql in test["sql"]]
    stock_before = gift_box_stock(conn)
    result = {"test": test, "sql": statements, "rejected": False, "error": None, "failed_step": None}

    conn.execute("BEGIN")
    try:
        for step, sql in enumerate(statements, start=1):
            result["failed_step"] = step
            conn.execute(sql)
        result["failed_step"] = None          # nothing failed (this would be a problem!)
    except sqlite3.IntegrityError as error:
        result["rejected"] = True
        result["error"] = f"sqlite3.IntegrityError: {error}"
    finally:
        conn.execute("ROLLBACK")              # always undo: tests never change our data

    if test["key"] == "stock":                # prove that steps 1–2 were undone
        oid = ids["order_id"]
        orders_left = conn.execute("SELECT COUNT(*) FROM orders WHERE order_id = ?", (oid,)).fetchone()[0]
        items_left = conn.execute("SELECT COUNT(*) FROM order_items WHERE order_id = ?", (oid,)).fetchone()[0]
        stock_after = gift_box_stock(conn)
        result["after"] = [
            (f"SELECT COUNT(*) FROM orders WHERE order_id = {oid};  →  {orders_left}", orders_left == 0),
            (f"SELECT COUNT(*) FROM order_items WHERE order_id = {oid};  →  {items_left}", items_left == 0),
            (f"Gift box stock before: {stock_before}, after ROLLBACK: {stock_after}", stock_after == stock_before),
        ]
    conn.close()
    return result


@app.route("/tests", methods=["GET", "POST"])
def rule_tests():
    results = {}
    if request.method == "POST":
        chosen = request.form.get("test", "all")
        for test in RULE_TESTS:
            if chosen in ("all", test["key"]) and test.get("ready", True):   # skip tests not built yet
                results[test["key"]] = run_rule_test(test)
    # SQL shown before a test runs, with the real ids filled in
    conn = db.connect()
    ids = free_ids(conn)
    conn.close()
    previews = {test["key"]: [sql.format(**ids) for sql in test["sql"]] for test in RULE_TESTS}
    return render_template("tests.html", tests=RULE_TESTS, results=results, previews=previews)


# ---------- 8. Next steps ----------

@app.route("/next")
def next_steps():
    return render_template("next.html")


# ---------- Footer: reset demo data ----------

@app.route("/reset", methods=["POST"])
def reset():
    db.reset_db()
    flash("Demo data reset: connecta.db was rebuilt from connecta_crm.sql.", "ok")
    return redirect(url_for("home"))


# ---------- Team features ----------
# Every file in features/ is one team member's part, with its own pages (a Flask Blueprint "bp").
# NAV = [(endpoint, label)] in that file adds links to the top menu.
# So each person only adds NEW files and nobody overwrites app.py.

# Languages: features/i18n.py replaces this tr() with the real translation. Without that file every text stays English.
HERO = {"hero_before": "A CRM for a ", "hero_grad": "small business", "hero_after": ""}


def english(text, **values):
    text = HERO.get(text, text)
    if "<" in text:                                  # our own texts with <strong> / <code>
        return Markup(text).format(**values)
    return text.format(**values) if values else text


app.jinja_env.globals["tr"] = english

EXTRA_NAV = []
for module_info in pkgutil.iter_modules(features.__path__):
    module = importlib.import_module(f"features.{module_info.name}")
    app.register_blueprint(module.bp)
    EXTRA_NAV.extend(getattr(module, "NAV", []))


@app.context_processor
def extra_nav():
    return {"extra_nav": EXTRA_NAV}


if __name__ == "__main__":
    db.ensure_db()                            # create connecta.db if it does not exist
    app.run(host="127.0.0.1", port=5000, debug=False)

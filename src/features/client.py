"""Client account – Dias (Architecture & Security).

A logged-in client has his own page /me:
  - how many orders and how much he bought (SUM, cancelled orders do not count) and the VIP progress;
  - his manager (CLIENTS.assigned_user_id -> USERS);
  - his orders with a small tracking bar; a New order he can cancel himself (products go back to stock);
  - "Ask for a call": a new task for his manager in TASKS (status Open).
Only for the client himself. The access rules (features/access.py) let a client open "client.*" pages.
"""
import sqlite3
from datetime import date, timedelta

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

import db

bp = Blueprint("client", __name__)
NAV = [("client.dashboard", "My account")]

# Let a logged-in client open these pages: the access rules (features/access.py) allow a client
# only the pages in CLIENT_OPEN, so we add ours there.
try:
    from features import access
    access.CLIENT_OPEN.update({"client.dashboard", "client.ask_for_call", "client.cancel_order"})
except ImportError:
    pass                                # no access rules in the project: every page is open anyway

VIP_FROM = 100000                       # a client who bought for 100,000 ₸ or more is a VIP
CALL_TITLE = "Client asked for a call"

ME_SQL = """SELECT c.client_id, c.full_name, c.phone, c.company_name, c.created_at,
       u.user_id AS manager_id, u.full_name AS manager, u.email AS manager_email
FROM clients c JOIN users u ON c.assigned_user_id = u.user_id
WHERE c.client_id = ?;"""

TOTALS_SQL = """SELECT COUNT(*) AS orders,
       COALESCE(SUM(CASE WHEN status <> 'Cancelled' THEN total_amount END), 0) AS spent
FROM orders WHERE client_id = ?;"""


def logged_in_client():
    """client_id of the logged-in client, or None."""
    login = session.get("login")
    return login["id"] if login and login["kind"] == "client" else None


def not_a_client():
    flash("Log in as a client to see your account.", "error")
    if "login.login_page" in current_app.view_functions:
        return redirect(url_for("login.login_page"))
    return redirect(url_for("home"))


@bp.route("/me")
def dashboard():
    client_id = logged_in_client()
    if client_id is None:
        return not_a_client()
    conn = db.connect()
    me = conn.execute(ME_SQL, (client_id,)).fetchone()
    totals = conn.execute(TOTALS_SQL, (client_id,)).fetchone()
    orders = conn.execute("SELECT order_id, order_date, delivery_date, status, total_amount FROM orders "
                          "WHERE client_id = ? ORDER BY order_id DESC", (client_id,)).fetchall()
    call_waiting = conn.execute("SELECT COUNT(*) FROM tasks WHERE client_id = ? AND status <> 'Done' AND title LIKE ?",
                                (client_id, CALL_TITLE + "%")).fetchone()[0]
    conn.close()
    return render_template("client_dashboard.html", me=me, totals=totals, orders=orders, vip_from=VIP_FROM,
                           vip_percent=min(100, round(totals["spent"] / VIP_FROM * 100)),
                           call_waiting=call_waiting, totals_sql=TOTALS_SQL.replace("?", str(client_id)))


@bp.route("/me/call", methods=["POST"])
def ask_for_call():
    client_id = logged_in_client()
    if client_id is None:
        return not_a_client()
    note = request.form.get("note", "").strip()[:100]
    conn = db.connect()
    waiting = conn.execute("SELECT COUNT(*) FROM tasks WHERE client_id = ? AND status <> 'Done' AND title LIKE ?",
                           (client_id, CALL_TITLE + "%")).fetchone()[0]
    if waiting:
        # one open request is enough: do not fill the manager's list with the same task
        flash("You already asked for a call. Your manager will call you soon.", "error")
    else:
        task_id = conn.execute("SELECT COALESCE(MAX(task_id), 0) + 1 FROM tasks").fetchone()[0]
        manager_id = conn.execute("SELECT assigned_user_id FROM clients WHERE client_id = ?", (client_id,)).fetchone()[0]
        due_time = f"{date.today() + timedelta(days=1)} 10:00"           # tomorrow at 10:00
        try:
            conn.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, 'Open')",
                         (task_id, client_id, manager_id, f"{CALL_TITLE}: {note}" if note else CALL_TITLE, due_time))
            flash(f"Request sent: task {task_id} for your manager (INSERT INTO tasks, status Open).", "ok")
        except sqlite3.IntegrityError as e:
            flash(f"Request not sent: {e}.", "error")
    conn.close()
    return redirect(url_for("client.dashboard"))


@bp.route("/me/orders/<int:order_id>/cancel", methods=["POST"])
def cancel_order(order_id):
    client_id = logged_in_client()
    if client_id is None:
        return not_a_client()
    conn = db.connect()
    order = conn.execute("SELECT client_id, status FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    if order is None or order["client_id"] != client_id:
        flash(f"Order {order_id} is not your order.", "error")
    elif order["status"] != "New":
        # after payment only the manager can cancel (money must go back)
        flash(f"Order {order_id} is {order['status']}: only a New order can be cancelled. Please call your manager.", "error")
    else:
        try:
            # same rule as the manager's "Cancelled" button: status + history + products back in stock
            db.change_order_status(conn, order_id, "New", "Cancelled", None)
            flash(f"Order {order_id} cancelled. The products went back to stock.", "ok")
        except sqlite3.IntegrityError as e:
            flash(f"Order {order_id} was not cancelled: {e}. Nothing was changed (ROLLBACK).", "error")
    conn.close()
    return redirect(url_for("client.dashboard"))

"""Access rules – Dias (Architecture & Security).

Who may see what (works together with the login page, session["login"]):
  - Admin (owner): sees everything.
  - Manager: sees only HIS orders; cannot open other managers' orders;
    cannot open Tables and SQL (they show the phones of ALL clients).
  - Client: sees only HIS OWN orders. Everything else (other clients, phones, tables, SQL) is closed.
  - Not logged in: demo mode, everything is open (so the class demo still works).
The check runs before EVERY page (before_app_request), so a hidden link is not enough to get in.
"""
from flask import Blueprint, redirect, render_template, request, session, url_for

import db

bp = Blueprint("access", __name__)

MANAGER_CLOSED = {"tables", "sql_page"}                 # pages with the data of all clients
CLIENT_OPEN = {"access.my_orders", "order_page", "static",
               "login.login_page", "login.staff_login", "login.client_login", "login.logout"}
OWNER_COLUMN = {"user": "user_id", "client": "client_id"}   # which column in ORDERS says "this is mine"


def denied(reason):
    return render_template("access_denied.html", reason=reason), 403


def owns_order(login, order_id):
    """True if this order belongs to the logged-in manager / client."""
    conn = db.connect()
    row = conn.execute(f"SELECT {OWNER_COLUMN[login['kind']]} FROM orders WHERE order_id = ?",
                       (order_id,)).fetchone()
    conn.close()
    return row is None or row[0] == login["id"]      # a missing order gives the normal 404 page


@bp.before_app_request
def check_access():
    login = session.get("login")
    if not login or login["role"] == "Admin":
        return None                                  # demo mode or owner: everything is open
    endpoint = request.endpoint

    if endpoint == "orders" or (endpoint == "home" and login["kind"] == "client"):
        return redirect(url_for("access.my_orders"))   # instead of ALL orders -> only my orders
    if endpoint in ("order_page", "change_status") and not owns_order(login, request.view_args["order_id"]):
        return denied("This order belongs to another " + ("manager." if login["kind"] == "user" else "client."))

    if login["role"] == "Manager" and endpoint in MANAGER_CLOSED:
        return denied("A manager does not need the phones of all clients. Only the Admin can open this page.")
    if login["kind"] == "client" and endpoint not in CLIENT_OPEN:
        return denied("A client can see only his own orders.")
    return None


@bp.route("/my/orders")
def my_orders():
    login = session.get("login")
    if not login:
        return redirect(url_for("orders"))
    column = "o.user_id" if login["kind"] == "user" else "o.client_id"
    sql = f"""SELECT o.order_id, o.order_date, c.full_name AS client, u.full_name AS manager, o.status, o.total_amount
FROM orders o JOIN clients c ON o.client_id = c.client_id JOIN users u ON o.user_id = u.user_id
WHERE {column} = ? ORDER BY o.order_id DESC;"""
    conn = db.connect()
    rows = conn.execute(sql, (login["id"],)).fetchall()
    conn.close()
    return render_template("my_orders.html", orders=rows, sql=sql.replace("?", str(login["id"])))

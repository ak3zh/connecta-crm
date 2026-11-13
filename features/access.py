"""Access rules, audit and ban – Dias (Architecture & Security).

Who may see what (works together with the login page, session["login"]):
  - Admin (owner): sees everything.
  - Manager: sees only HIS orders; cannot open other managers' orders;
    cannot open Tables, SQL and Audit (they show the data of ALL clients).
  - Warehouse: only the Warehouse page.
  - Client: sees only HIS OWN orders. Everything else (other clients, phones, tables, SQL) is closed.
  - Not logged in: demo mode, everything is open (so the class demo still works).
The check runs before EVERY page (before_app_request), so a hidden link is not enough to get in.

Audit: every POST (an action that changes something), every denied page (403) and every ban (429)
is written to AUDIT_LOG: when, who (role + id), what (method + page), result.
Ban: a client who sends more than LIMIT requests in WINDOW seconds is banned for BAN_SECONDS.
"""
import sqlite3
import time
from datetime import datetime

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

import db

bp = Blueprint("access", __name__)
NAV = [("access.audit", "Audit")]

MANAGER_CLOSED = {"tables", "sql_page", "access.audit"}    # pages with the data of all clients
CLIENT_OPEN = {"access.my_orders", "order_page", "static",
               "login.login_page", "login.staff_login", "login.client_login", "login.logout"}
ALWAYS_OPEN = {"static", "login.login_page", "login.staff_login", "login.client_login", "login.logout"}
OWNER_COLUMN = {"user": "user_id", "client": "client_id"}   # which column in ORDERS says "this is mine"

LIMIT, WINDOW, BAN_SECONDS = 20, 10, 60    # more than 20 requests in 10 seconds -> banned for 60 seconds
HITS = {}       # client_id -> times of the last requests
BANNED = {}     # client_id -> time when the ban ends


def denied(reason, code=403):
    return render_template("access_denied.html", reason=reason, code=code), code


def owns_order(login, order_id):
    """True if this order belongs to the logged-in manager / client."""
    conn = db.connect()
    row = conn.execute(f"SELECT {OWNER_COLUMN[login['kind']]} FROM orders WHERE order_id = ?",
                       (order_id,)).fetchone()
    conn.close()
    return row is None or row[0] == login["id"]      # a missing order gives the normal 404 page


def too_many_requests(client_id):
    """Count the requests of one client. True = banned now."""
    now = time.time()
    if BANNED.get(client_id, 0) > now:
        return True
    recent = [t for t in HITS.get(client_id, []) if t > now - WINDOW] + [now]
    HITS[client_id] = recent
    if len(recent) > LIMIT:
        BANNED[client_id] = now + BAN_SECONDS
        return True
    return False


@bp.before_app_request
def check_access():
    login = session.get("login")
    if not login or login["role"] == "Admin":
        return None                                  # demo mode or owner: everything is open
    endpoint = request.endpoint

    # Log in / log out still work during a ban, so the person can leave the account
    if login["kind"] == "client" and endpoint not in ALWAYS_OPEN and too_many_requests(login["id"]):
        return denied(f"Too many requests: more than {LIMIT} in {WINDOW} seconds. "
                      f"You are banned for {BAN_SECONDS} seconds.", 429)

    if login["role"] == "Warehouse" and endpoint not in ALWAYS_OPEN and not (endpoint or "").startswith("warehouse."):
        if endpoint == "home" and "warehouse.dashboard" in current_app.view_functions:
            return redirect(url_for("warehouse.dashboard"))
        return denied("Warehouse staff work only on the Warehouse page.")

    if endpoint == "orders" or (endpoint == "home" and login["kind"] == "client"):
        return redirect(url_for("access.my_orders"))   # instead of ALL orders -> only my orders
    if endpoint in ("order_page", "change_status") and not owns_order(login, request.view_args["order_id"]):
        return denied("This order belongs to another " + ("manager." if login["kind"] == "user" else "client."))

    if login["role"] == "Manager" and endpoint in MANAGER_CLOSED:
        return denied("A manager does not need the data of all clients. Only the Admin can open this page.")
    if login["kind"] == "client" and endpoint not in CLIENT_OPEN:
        return denied("A client can see only his own orders.")
    return None


@bp.after_app_request
def write_audit(response):
    """Write one AUDIT_LOG row for every action (POST), denied page (403) and ban (429)."""
    if request.method != "POST" and response.status_code not in (403, 429):
        return response
    login = session.get("login") or {"role": "Guest", "id": None}
    if response.status_code in (403, 429):
        result = "Denied" if response.status_code == 403 else "Banned"
    elif response.status_code >= 400 or any(c == "error" for c, _ in session.get("_flashes", [])):
        result = "Error"                             # e.g. a wrong password or a rule that rejected the data
    else:
        result = "OK"
    try:
        conn = db.connect()
        # log_id is INTEGER PRIMARY KEY: SQLite gives the next number by itself
        conn.execute("INSERT INTO audit_log (created_at, actor_role, actor_id, action, result) VALUES (?, ?, ?, ?, ?)",
                     (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), login["role"], login["id"],
                      f"{request.method} {request.path}", result))
        conn.close()
    except sqlite3.Error:
        pass                                         # the audit must never break the page itself
    return response


@bp.route("/audit")
def audit():
    conn = db.connect()
    rows = conn.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 50").fetchall()
    totals = conn.execute("SELECT result, COUNT(*) AS n FROM audit_log GROUP BY result").fetchall()
    conn.close()
    return render_template("audit.html", rows=rows, totals=totals,
                           limit=LIMIT, window=WINDOW, ban=BAN_SECONDS)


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

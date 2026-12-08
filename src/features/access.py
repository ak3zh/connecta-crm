"""Role based access, activity logging, and request limits.

Who may see what (works together with the login page, session["login"]):
  - Admin (owner): sees everything.
  - Manager: can view and update every order, but cannot open the audit log.
  - Warehouse: only the Warehouse page.
  - Client: sees only HIS OWN orders. Other clients and staff pages are closed.
  - Not logged in: demo mode may allow public access to app pages.
The check runs before EVERY page (before_app_request), so a hidden link is not enough to get in.

Audit: every POST (an action that changes something), every error page
(403, 404, 429, 500) is written to AUDIT_LOG: when, who (role + id), what (method + page), the category
(Orders, Clients, Login ...), the HTTP status, the result (OK, DB rejected, Login failed ...) and the
detail = the message the user saw, so we know WHERE and WHY something went wrong.
Ban: a client who sends more than LIMIT requests in WINDOW seconds is banned for BAN_SECONDS.
"""
import html
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for

import db
from features.check import account_state

bp = Blueprint("access", __name__)
NAV = [("access.audit", "Audit")]

MANAGER_CLOSED = {"sql_page", "access.audit"}
SIGN_IN_ENDPOINTS = {"login.staff_login", "login.client_login", "warehouse.login"}
CLIENT_OPEN = {"access.my_orders", "order_page", "static",
               "login.login_page", "login.staff_login", "login.client_login", "login.logout"}
ALWAYS_OPEN = {"static", "login.login_page", "login.staff_login", "login.client_login", "login.logout",
               "warehouse.login", "warehouse.register"}
OWNER_COLUMN = {"client": "client_id"}
# 2.9 (several businesses): pages every logged-in employee may open (his businesses, change password),
# and SYSTEM pages that show the data of ALL businesses: only the owner of the system (USERS.role = 'Admin').
# The Admin of one business (e.g. somebody who created his own business) does not get them.
STAFF_OPEN = set()
ANY_LOGIN = set()                                    # every logged-in person, clients too (change password)
WAREHOUSE_OPEN = set()                               # pages of other parts a storekeeper may open too ("What to buy")
SYSTEM_PAGES = {"sql_page", "access.audit", "reset"}
SYSTEM_PREFIXES = ("check.", "backup.", "security.", "mail.")
SYNC_LOGIN = []                                      # functions (conn, login) -> login, e.g. features/business.py

LIMIT, WINDOW, BAN_SECONDS = 20, 10, 60    # more than 20 requests in 10 seconds -> banned for 60 seconds
HITS = {}       # client_id -> times of the last requests
BANNED = {}     # client_id -> time when the ban ends


def denied(reason, code=403):
    return render_template("access_denied.html", reason=reason, code=code), code


def owns_order(login, order_id):
    """Clients can open only their own orders; staff with order access can open all orders."""
    if login["kind"] != "client":
        return True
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
    # Remember how many messages wait in the session now: the audit takes only the NEW ones of this request
    g.old_flashes = len(session.get("_flashes", []))
    login = session.get("login")
    endpoint = request.endpoint
    g.login_at_start = login
    if login and endpoint not in {"static", "login.logout"}:
        state = login_state(login)
        if not state or state["deleted_at"] or state["version"] != login.get("archive_version"):
            session.pop("login", None)
            session.pop("archive_csrf", None)
            return redirect(url_for("login.login_page"))
        synced = {**login, "role": state["role"]}
        if SYNC_LOGIN:                               # the role in the CHOSEN business (features/business.py)
            with closing(db.connect()) as conn:
                for sync in SYNC_LOGIN:
                    synced = sync(conn, synced)
        if synced != login:
            login = synced
            session["login"] = login
            g.login_at_start = login
    if not login:
        if not current_app.config.get("DEMO_MODE", False) and endpoint not in ALWAYS_OPEN:
            return redirect(url_for("login.login_page"))
        return None
    if is_system_page(endpoint) and not system_admin(login):
        return denied("This page shows the data of every business: only the owner of the system may open it.")
    if login["role"] == "Admin":
        return None                                  # demo mode or owner: everything is open
    if login["kind"] == "user" and endpoint in STAFF_OPEN or endpoint in ANY_LOGIN:
        return None                                  # every employee: his businesses; everybody: change password

    # Log in / log out still work during a ban, so the person can leave the account
    if login["kind"] == "client" and endpoint not in ALWAYS_OPEN and too_many_requests(login["id"]):
        return denied(f"Too many requests: more than {LIMIT} in {WINDOW} seconds. "
                      f"You are banned for {BAN_SECONDS} seconds.", 429)

    if login["role"] == "Warehouse" and not can_open(login, endpoint):
        if endpoint == "home" and "warehouse.dashboard" in current_app.view_functions:
            return redirect(url_for("warehouse.dashboard"))
        return denied("Warehouse staff work only on the Warehouse page.")

    if endpoint == "home" and login["kind"] == "client" and "client.dashboard" in current_app.view_functions:
        return redirect(url_for("client.dashboard"))    # a client starts on his own account page (features/client.py)
    if (endpoint == "orders" or endpoint == "home") and login["kind"] == "client":
        return redirect(url_for("access.my_orders"))   # instead of ALL orders -> only my orders
    if login["kind"] == "client" and endpoint in ("order_page", "change_status") \
            and not owns_order(login, request.view_args["order_id"]):
        return denied("This order belongs to another client.")

    if login["kind"] == "client" and not can_open(login, endpoint):
        return denied("A client can see only his own orders.")
    if not can_open(login, endpoint):
        return denied("You do not have permission to view this page.")
    return None


def login_state(login):
    kind = "employee" if login["kind"] == "user" else "client"
    with closing(db.connect()) as conn:
        return account_state(conn, kind, login["id"])


def validate_new_login(response):
    login = session.get("login")
    if (request.endpoint not in SIGN_IN_ENDPOINTS or request.method != "POST"
            or not login or login is getattr(g, "login_at_start", None)):
        return response
    state = login_state(login)
    session.pop("archive_csrf", None)
    if state and not state["deleted_at"]:
        if state["version"] is not None:
            session["login"] = {**login, "archive_version": state["version"]}
        return response
    session.pop("login", None)
    session["_flashes"] = session.get("_flashes", [])[:getattr(g, "old_flashes", 0)]
    flash("Wrong email or password", "error")
    endpoint = "warehouse.login" if request.endpoint == "warehouse.login" else "login.login_page"
    return redirect(url_for(endpoint))


def is_system_page(endpoint):
    endpoint = endpoint or ""
    return endpoint in SYSTEM_PAGES or endpoint.startswith(SYSTEM_PREFIXES)


def system_admin(login):
    """The owner of the whole system. Without the businesses feature: every Admin, as before."""
    return bool(login and login["kind"] == "user" and login.get("system_admin", login["role"] == "Admin"))


def can_open(login, endpoint):
    """True if this person may open the page. The SAME rules are used for the check above
    and for the top menu, so the menu never shows a page that would say "Access denied"."""
    endpoint = endpoint or ""
    if endpoint.startswith("check.") or endpoint == "access.audit":
        return bool(login and login["kind"] == "user" and login["role"] == "Admin" and system_admin(login))
    if not login:
        return current_app.config.get("DEMO_MODE", False) or endpoint in ALWAYS_OPEN
    if is_system_page(endpoint) and not system_admin(login):
        return False
    if login["role"] == "Admin":
        return True                                  # the owner can open every page
    if endpoint in ANY_LOGIN or (login["kind"] == "user" and endpoint in STAFF_OPEN):
        return True
    if login["role"] == "Warehouse":
        return (endpoint in ALWAYS_OPEN or endpoint in {"users.change_password"} or endpoint in WAREHOUSE_OPEN
                or endpoint.startswith("warehouse."))
    if login["kind"] == "client":
        return endpoint in CLIENT_OPEN or endpoint.startswith("client.")    # + his account pages
    if endpoint.startswith(("warehouse.", "client.")):
        return False                                 # a manager does not work on the warehouse or client pages
    return endpoint not in MANAGER_CLOSED


@bp.app_context_processor
def menu_rules():
    """Share the role-aware navigation check with templates."""
    return {"can_open": lambda endpoint: can_open(session.get("login"), endpoint)}


# ----- Audit -----

# Category = which part of the CRM. The first matching start of the page address wins.
CATEGORIES = [("/warehouse/login", "Login"), ("/warehouse/register", "Login"), ("/login", "Login"),
              ("/logout", "Login"), ("/warehouse", "Warehouse"), ("/products", "Warehouse"),
              ("/orders", "Orders"), ("/my/orders", "Orders"), ("/clients", "Clients"), ("/me", "Clients"),
              ("/tasks", "Tasks"), ("/users", "Security"),
              ("/change-password", "Security"), ("/audit", "Security"), ("/check", "Database")]
CATEGORY_NAMES = ["Orders", "Clients", "Tasks", "Warehouse", "Login", "Database", "Security", "Other"]
RESULTS = ["OK", "Error", "DB rejected", "Login failed", "Not found", "Denied", "Banned", "Server error"]


def category_of(path):
    return next((name for start, name in CATEGORIES if path.startswith(start)), "Other")


def new_flashes():
    """Messages (kind, text) added by THIS request, not the old ones that still wait in the session."""
    return session.get("_flashes", [])[getattr(g, "old_flashes", 0):]


def error_message(response):
    """The red message the user saw: a flash message, or a red box inside the page (msg-error)."""
    errors = [message for kind, message in new_flashes() if kind == "error"]
    if errors:
        return errors[-1]
    if response.mimetype == "text/html" and not response.direct_passthrough:
        # class="msg msg-error" = the red box of the page itself (old messages are shown as "toast msg msg-error")
        found = re.search(r'class="msg msg-error"[^>]*>(.*?)</div>', response.get_data(as_text=True), re.S)
        if found:
            text = re.sub(r"<[^>]+>|×", " ", found.group(1))           # remove HTML tags and the close button
            return html.unescape(" ".join(text.split()))
    return None


def result_of(response, category, message):
    """Turn the HTTP status and the message into one clear result."""
    status = response.status_code
    if status == 400:
        return "Error"
    if status == 403:
        return "Denied"
    if status == 429:
        return "Banned"
    if status == 404:
        return "Not found"
    if status >= 500:
        return "Server error"
    if message is None:
        return "OK"
    if category == "Login":
        return "Login failed"
    if re.search(r"\b(?:CHECK|UNIQUE|FOREIGN KEY|NOT NULL) constraint failed\b", message, re.I):
        return "DB rejected"
    return "Error"


def insert_audit(conn, created_at, actor_role, actor_id, action, result, category, status, detail):
    conn.execute("INSERT INTO audit_log (created_at, actor_role, actor_id, action, result, category, http_status, detail) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (created_at, actor_role, actor_id, action, result, category, status, (detail or "")[:300] or None))


@bp.after_app_request
def write_audit(response):
    """Write one AUDIT_LOG row for every action (POST) and every error page (403, 404, 429, 500)."""
    response = validate_new_login(response)
    if getattr(g, "skip_request_audit", False):
        return response
    if request.method != "POST" and response.status_code not in (403, 404, 429) and response.status_code < 500:
        return response
    if request.endpoint == "static" or request.path == "/favicon.ico":
        return response                              # the browser asks for these by itself: not a user action
    login = session.get("login")
    if request.endpoint == "login.logout":
        login = getattr(g, "login_at_start", None)
    login = login or {"role": "Guest", "id": None}
    category = category_of(request.path)
    message = error_message(response)
    if message is None and response.status_code in (403, 429):
        message = "Access denied" if response.status_code == 403 else "Too many requests"
    if message is None:                              # for a good action keep the green message, if any
        oks = [text for kind, text in new_flashes() if kind == "ok"]
        detail = oks[-1] if oks else None
    else:
        detail = message
    try:
        with closing(db.connect()) as conn:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insert_audit(conn, stamp, login["role"], login["id"], f"{request.method} {request.path}",
                         result_of(response, category, message), category, response.status_code, detail)
    except sqlite3.Error:
        pass                                         # the audit must never break the page itself
    return response


SORTS = {"new": "a.log_id DESC", "old": "a.log_id ASC", "result": "a.result, a.log_id DESC",
         "who": "a.actor_role, a.actor_id, a.log_id DESC"}

# LEFT JOIN: the name of the user or the client (a guest has none)
AUDIT_SQL = """SELECT a.*, CASE a.actor_role WHEN 'Client' THEN c.full_name ELSE u.full_name END AS who
FROM audit_log a
LEFT JOIN users u   ON a.actor_role <> 'Client' AND u.user_id = a.actor_id
LEFT JOIN clients c ON a.actor_role = 'Client' AND c.client_id = a.actor_id"""


@bp.route("/audit")
def audit():
    # Filters come from the address, e.g. /audit?category=Orders&result=DB+rejected&sort=old.
    # Only values from our own lists are used, so nobody can put SQL into the address.
    category = request.args.get("category") if request.args.get("category") in CATEGORY_NAMES else None
    result = request.args.get("result") if request.args.get("result") in RESULTS else None
    problems = request.args.get("problems") == "1"
    sort = request.args.get("sort") if request.args.get("sort") in SORTS else "new"

    event = request.args.get("event")
    event = event if event in ("archive", "restore") else None
    kind = request.args.get("kind")
    kind = kind if kind in ("client", "employee") else None
    account_id = request.args.get("account_id", type=int)
    account_id = account_id if account_id and account_id > 0 else None

    where, params = [], []
    if event or kind or account_id:
        where.append("(a.action GLOB ? OR a.action GLOB ?)")
        target = f"{kind or '*'} #{account_id or '*'}"
        params.extend(f"{action.title()} {target}" if not event or event == action else ""
                      for action in ("archive", "restore"))
    if category:
        where.append("a.category = ?")
        params.append(category)
    if result:
        where.append("a.result = ?")
        params.append(result)
    if problems:
        where.append("a.result <> 'OK'")
    sql = AUDIT_SQL + (" WHERE " + " AND ".join(where) if where else "") + f" ORDER BY {SORTS[sort]} LIMIT 100;"

    conn = db.connect()
    rows = conn.execute(sql, params).fetchall()
    by_category = dict(conn.execute("SELECT category, COUNT(*) FROM audit_log GROUP BY category").fetchall())
    by_result = dict(conn.execute("SELECT result, COUNT(*) FROM audit_log GROUP BY result").fetchall())
    total = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    conn.close()
    return render_template("audit.html", rows=rows, total=total, by_category=by_category, by_result=by_result,
                           categories=CATEGORY_NAMES, results=RESULTS, chosen={"category": category, "result": result,
                           "problems": problems, "sort": sort, "event": event,
                           "kind": kind, "account_id": account_id},
                           limit=LIMIT, window=WINDOW, ban=BAN_SECONDS)


@bp.route("/my/orders")
def my_orders():
    login = session.get("login")
    if not login:
        return redirect(url_for("orders"))
    if login["kind"] == "user":
        return redirect(url_for("orders"))
    column = "o.user_id" if login["kind"] == "user" else "o.client_id"
    sql = f"""SELECT o.order_id, o.order_date, c.full_name AS client, o.status, o.total_amount,
       COALESCE(SUM(oi.quantity), 0) AS quantity
FROM orders o JOIN clients c ON o.client_id = c.client_id
LEFT JOIN order_items oi ON oi.order_id = o.order_id
WHERE {column} = ? GROUP BY o.order_id, c.full_name ORDER BY o.order_id DESC;"""
    conn = db.connect()
    rows = conn.execute(sql, (login["id"],)).fetchall()
    conn.close()
    return render_template("my_orders.html", orders=rows)

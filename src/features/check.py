"""Database check – Almas (Data & Database).

1) Structure: for every table show its primary key, its foreign keys and how many rows it has.
2) Rules: for every column – NULL allowed or not, UNIQUE, CHECK (read live from the database).
3) Health: PRAGMA integrity_check (file is OK) and PRAGMA foreign_key_check (no orphan rows).
4) Proof: try to save BAD data – ids that do not exist, a wrong phone or email, price 0,
   duplicates, a hard delete, a new order for a deleted client. The database must reject
   every one of them, and ROLLBACK keeps the data unchanged.
5) Account archive: administrators can archive and restore clients and employees.
   Orders, tasks, and staff references are retained.
6) Several businesses (Database 2.9): the bad-data tests also try to MIX two businesses – a product of the
   print house in an order of the wholesale shop, a manager who does not work in the business of the client,
   a business without an Admin. The TRIGGERS in connecta_crm.sql reject all of them.
"""
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from importlib.util import find_spec
from secrets import compare_digest, token_hex

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

import db
from features.i18n import translate as tr

bp = Blueprint("check", __name__)
NAV = [("check.check_page", "DB check")]

TABLES = ["businesses", "users", "business_members", "clients", "products", "deliveries", "orders", "order_items", "order_status_history", "tasks", "audit_log"]

# Bad data: (group, what we try, which rule must stop it, SQL steps). Every test runs inside BEGIN ... ROLLBACK.
BAD_DATA = [
    ("Missing id", "Order line for order 9999", "FOREIGN KEY",
     ["INSERT INTO order_items VALUES (100, 9999, 1, 1, 12500);"]),
    ("Missing id", "Order line for product 99", "FOREIGN KEY",
     ["INSERT INTO order_items VALUES (100, 5001, 99, 1, 12500);"]),
    ("Missing id", "Task for client 777", "FOREIGN KEY",
     ["INSERT INTO tasks VALUES (100, 777, 2, 'Call nobody', '2026-11-05 10:00', 'Open');"]),
    ("Missing id", "Client for manager 99", "FOREIGN KEY",
     ["INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
      "VALUES (200, 'No manager', '+77019999999', 99, '2026-11-04');"]),
    ("Wrong data", "Phone in a wrong format (87010000005)", "CHECK phone",
     ["INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
      "VALUES (200, 'Bad Phone', '87010000005', 2, '2026-11-17');"]),
    ("Wrong data", "Email in a wrong format (not-an-email)", "CHECK email",
     ["INSERT INTO users (user_id, full_name, email, role, password_hash) "
      "VALUES (100, 'Bad Email', 'not-an-email', 'Manager', 'hash');"]),
    ("Wrong data", "Product with price 0", "CHECK price > 0",
     ["INSERT INTO products (product_id, product_name, price, stock_quantity, barcode) "
      "VALUES (100, 'Free sample', 0, 10, '2000000001005');"]),
    ("Duplicate", "Same phone as Aru Flowers", "UNIQUE phone",
     ["INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
      "VALUES (200, 'Aru Flowers copy', '+77010000001', 2, '2026-11-17');"]),
    ("Duplicate", "Same email as Dana Manager", "UNIQUE email",
     ["INSERT INTO users (user_id, full_name, email, role, password_hash) "
      "VALUES (100, 'Dana Copy', 'dana@example.kz', 'Manager', 'hash');"]),
    ("Duplicate", "Order 5001 again (same primary key)", "PRIMARY KEY",
     ["INSERT INTO orders (order_id, client_id, user_id, order_date, status, total_amount) "
      "VALUES (5001, 101, 2, '2026-11-17', 'New', 12500);"]),
    ("Delete", "Hard delete of a client who has orders", "ON DELETE RESTRICT",
     ["DELETE FROM clients WHERE client_id = 101;"]),
    ("Delete", "New order for a deleted client", "TRIGGER (soft delete)",
     ["UPDATE clients SET deleted_at = '2026-11-17 10:00' WHERE client_id = 104;",
      "INSERT INTO orders (order_id, client_id, user_id, order_date, status, total_amount) "
      "VALUES (6000, 104, 3, '2026-11-17', 'New', 9500);"]),
    ("Business", "Print-house product in wholesale order 5001", "TRIGGER (one business)",
     ["INSERT INTO products (product_id, product_name, price, stock_quantity, barcode, business_id) "
      "VALUES (100, 'Astana Daily (pack of 50)', 6000, 10, '2000000001005', 2);",
      "INSERT INTO order_items VALUES (100, 5001, 100, 1, 6000);"]),
    ("Business", "Order of a print-house client made by Dana (works only in the wholesale shop)", "TRIGGER (one business)",
     ["INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at, business_id) "
      "VALUES (200, 'Corner News Kiosk', '+77020000001', 3, '2026-11-17', 2);",
      "INSERT INTO orders (order_id, client_id, user_id, order_date, status, total_amount) "
      "VALUES (6001, 200, 2, '2026-11-17', 'New', 6000);"]),
    ("Business", "Remove the only Admin of the print house", "TRIGGER (keep an Admin)",
     ["DELETE FROM business_members WHERE business_id = 2 AND user_id = 1;"]),
]


def existing_tables(conn):
    present = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    return [name for name in (*TABLES, "password_resets", "account_archive") if name in present]


def table_structure(conn):
    rows = []
    for name in existing_tables(conn):
        pk = [c["name"] for c in conn.execute(f"PRAGMA table_info({name})") if c["pk"]]
        fks = [f'{fk["from"]} → {fk["table"]}.{fk["to"]} ({fk["on_delete"]})'
               for fk in conn.execute(f"PRAGMA foreign_key_list({name})")]
        total = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        rows.append({"table": name, "pk": ", ".join(pk), "fks": list(reversed(fks)), "rows": total})
    return rows


def checks_of(create_sql):
    """All CHECK (...) parts of a CREATE TABLE text. We count brackets because a CHECK can have ( ) inside."""
    found = []
    for match in re.finditer(r"CHECK\s*\(", create_sql):
        depth, start = 1, match.end()
        end = start
        while depth:
            depth += {"(": 1, ")": -1}.get(create_sql[end], 0)
            end += 1
        found.append(create_sql[start:end - 1])
    return found


def column_rules(conn):
    """One row per column: table, column, type, NULL allowed?, UNIQUE?, CHECK rules for this column."""
    rows = []
    for name in existing_tables(conn):
        create_sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()[0]
        checks = checks_of(create_sql)
        unique = set()
        for index in conn.execute(f"PRAGMA index_list({name})"):
            if index["unique"] and index["origin"] == "u":
                unique.update(c["name"] for c in conn.execute(f'PRAGMA index_info("{index["name"]}")'))
        for col in conn.execute(f"PRAGMA table_info({name})"):
            rows.append({"table": name, "column": col["name"], "type": col["type"],
                         "null": "PK" if col["pk"] else ("NOT NULL" if col["notnull"] else "NULL allowed"),
                         "unique": col["name"] in unique or bool(col["pk"]),
                         "checks": [c for c in checks if re.search(rf"\b{col['name']}\b", c)]})
    return rows


def include_delivery_date(sql):
    if not sql.startswith("INSERT INTO orders ("):
        return sql
    return sql.replace("order_date, status", "order_date, delivery_date, status").replace(
        "'2026-11-17', 'New'", "'2026-11-17', '2026-11-18', 'New'")


def try_bad_data(conn):
    """Run every bad SQL inside a transaction, catch the error, then ROLLBACK."""
    results = []
    has_delivery_date = any(column["name"] == "delivery_date" for column in conn.execute("PRAGMA table_info(orders)"))
    for group, label, rule, statements in BAD_DATA:
        steps = [include_delivery_date(sql) if has_delivery_date else sql for sql in statements]
        result = {"group": group, "label": label, "rule": rule, "sql": "\n".join(steps),
                  "rejected": False, "error": "saved – this is a problem!"}
        conn.execute("BEGIN")
        try:
            for sql in steps:
                conn.execute(sql)
        except sqlite3.IntegrityError as error:
            result.update(rejected=True, error=f"sqlite3.IntegrityError: {error}")
        except sqlite3.OperationalError as error:
            result["error"] = f"Could not run this check: {error}"
        finally:
            conn.execute("ROLLBACK")          # never change our data
        results.append(result)
    return results


ACCOUNT_TABLES = {"client": ("clients", "client_id"), "employee": ("users", "user_id")}
MAX_REASON_LENGTH = 300
CLIENT_ACTIONS = {
    "clients.delete_client": "archive",
    "clients.restore_client": "restore",
    "check.delete_client": "archive",
    "check.restore_client": "restore",
}


def archive_exists(conn):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'account_archive'").fetchone()


def ensure_archive(conn):
    """Create the feature's metadata table on first use, within the caller's transaction."""
    if archive_exists(conn):
        return
    conn.execute("""CREATE TABLE account_archive (
        kind TEXT NOT NULL CHECK (kind IN ('client', 'employee')),
        account_id INTEGER NOT NULL,
        version TEXT NOT NULL,
        deleted_at TEXT,
        deleted_by INTEGER,
        reason TEXT,
        PRIMARY KEY (kind, account_id)
    )""")
    # Existing staff management counts all admins. Keep its separate role and
    # maintenance operations from removing the last active administrator.
    active_admin = """NOT EXISTS (
        SELECT 1 FROM account_archive
        WHERE kind = 'employee' AND account_id = OLD.user_id AND deleted_at IS NOT NULL
    ) AND NOT EXISTS (
        SELECT 1 FROM users u
        WHERE u.user_id <> OLD.user_id AND u.role = 'Admin' AND NOT EXISTS (
            SELECT 1 FROM account_archive
            WHERE kind = 'employee' AND account_id = u.user_id AND deleted_at IS NOT NULL
        )
    )"""
    for name, event, extra in (
        ("archive_keep_admin_role", "UPDATE OF role", "AND NEW.role <> 'Admin'"),
        ("archive_keep_admin_account", "DELETE", ""),
    ):
        conn.execute(f"""CREATE TRIGGER {name} BEFORE {event} ON users
            WHEN OLD.role = 'Admin' {extra} AND {active_admin}
            BEGIN SELECT RAISE(ABORT, 'The last active Admin must remain active.'); END""")
    for kind, (table, key) in ACCOUNT_TABLES.items():
        conn.execute(f"""CREATE TRIGGER archive_cleanup_{table} AFTER DELETE ON {table}
            BEGIN DELETE FROM account_archive WHERE kind = '{kind}' AND account_id = OLD.{key}; END""")


def archive_join(conn, kind, key):
    if archive_exists(conn):
        return f"LEFT JOIN account_archive a ON a.kind = ? AND a.account_id = t.{key}", (kind,)
    return ("LEFT JOIN (SELECT NULL version, NULL deleted_at, NULL deleted_by, NULL reason) a ON 0", ())


def account_state(conn, kind, account_id):
    table, key = ACCOUNT_TABLES[kind]
    join, params = archive_join(conn, kind, key)
    deleted_at = "t.deleted_at" if kind == "client" else "a.deleted_at"
    role = "t.role" if kind == "employee" else "'Client'"
    return conn.execute(f"""SELECT t.full_name, {role} AS role, {deleted_at} AS deleted_at, a.version
        FROM {table} t {join} WHERE t.{key} = ?""", (*params, account_id)).fetchone()


def accounts_for_review(conn, kind, status):
    table, key = ACCOUNT_TABLES[kind]
    join, params = archive_join(conn, kind, key)
    deleted_at = "t.deleted_at" if kind == "client" else "a.deleted_at"
    label = "t.phone" if kind == "client" else "t.role"
    compare = "IS NOT NULL" if status == "archived" else "IS NULL"
    return conn.execute(f"""SELECT t.{key} AS id, t.full_name, {label} AS label,
        {deleted_at} AS deleted_at, a.reason, a.deleted_by, u.full_name AS actor
        FROM {table} t {join} LEFT JOIN users u ON u.user_id = a.deleted_by
        WHERE {deleted_at} {compare} ORDER BY t.full_name COLLATE NOCASE, t.{key}""", params).fetchall()


def archive_admin():
    login = session.get("login") or {}
    if login.get("kind") != "user" or login.get("role") != "Admin":
        abort(403)
    return login["id"]


@bp.route("/check", methods=["GET", "POST"])
def check_page():
    archive_admin()
    with closing(db.connect()) as conn:
        structure = table_structure(conn)
        rules = column_rules(conn)
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        orphans = conn.execute("PRAGMA foreign_key_check").fetchall()
        results = try_bad_data(conn) if request.method == "POST" else None
    return render_template("check.html", structure=structure, rules=rules, integrity=integrity,
                           orphans=orphans, results=results, groups=list(dict.fromkeys(b[0] for b in BAD_DATA)))


@bp.get("/check/accounts")
def accounts():
    archive_admin()
    kind = request.args.get("kind", "client")
    status = request.args.get("status", "active")
    if kind not in ACCOUNT_TABLES or status not in ("active", "archived"):
        abort(404)
    with closing(db.connect()) as conn:
        rows = accounts_for_review(conn, kind, status)
    return render_template("check_accounts.html", kind=kind, status=status, accounts=rows)


@bp.before_app_request
def redirect_client_actions():
    action = CLIENT_ACTIONS.get(request.endpoint)
    if action:
        archive_admin()
        g.skip_request_audit = True
        return redirect(url_for("check.account_action", kind="client", account_id=request.view_args["client_id"],
                                action=action), code=303)


if find_spec("features.clients") is None:
    # Older snapshots expose these actions only through DB Check.
    @bp.post("/clients/<int:client_id>/delete")
    def delete_client(client_id):
        return redirect_client_actions()

    @bp.post("/clients/<int:client_id>/restore")
    def restore_client(client_id):
        return redirect_client_actions()


@bp.route("/check/accounts/<kind>/<int:account_id>/<action>", methods=["GET", "POST"])
def account_action(kind, account_id, action):
    actor_id = archive_admin()
    if kind not in ACCOUNT_TABLES or action not in ("archive", "restore"):
        abort(404)
    reason = request.form.get("reason", "").strip()
    archiving = action == "archive"
    # back=card: opened from the client card (features/flow.py) -> after the action go back to that card
    back = "card" if kind == "client" and request.values.get("back") == "card" else ""
    with closing(db.connect()) as conn:
        if request.method == "GET":
            target = account_state(conn, kind, account_id)
            if target is None:
                abort(404)
            if "archive_csrf" not in session:
                session["archive_csrf"] = token_hex(32)
            return render_template("check_accounts.html", kind=kind, account_id=account_id, action=action,
                                   target=target, token=session["archive_csrf"], reason=reason, back=back)

        token = session.get("archive_csrf")
        if not token or not compare_digest(token.encode(), request.form.get("csrf_token", "").encode()):
            abort(403)
        conn.execute("BEGIN IMMEDIATE")
        try:
            actor = account_state(conn, "employee", actor_id)
            if not actor or actor["role"] != "Admin" or actor["deleted_at"]:
                abort(403)
            target = account_state(conn, kind, account_id)
            if target is None:
                abort(404)
            if bool(target["deleted_at"]) == archiving:
                error = tr("This account is already in the requested state.")
            elif archiving and not 1 <= len(reason) <= MAX_REASON_LENGTH:
                error = tr("Enter a reason between 1 and {limit} characters.", limit=MAX_REASON_LENGTH)
            elif archiving and kind == "employee" and account_id == actor_id:
                error = tr("You cannot archive your own account.")
            else:
                error = None
            if error:
                flash(error, "error")
                return render_template("check_accounts.html", kind=kind, account_id=account_id, action=action,
                                       target=target, token=token, reason=reason, back=back), 400

            change_archive(conn, kind, account_id, action, reason, actor_id, target)
            conn.commit()
        finally:
            if conn.in_transaction:
                conn.rollback()
    g.skip_request_audit = True
    if back == "card":
        flash(tr("Client deleted (moved to the archive). Orders and tasks are kept; you can restore the client.")
              if archiving else tr("Client restored: the client is active again."), "ok")
        return redirect(url_for("flow.client_card", client_id=account_id), code=303)
    flash(tr("Account moved to the archive.") if archiving else tr("Account restored."), "ok")
    return redirect(url_for("check.accounts", kind=kind, status="archived" if archiving else "active"), code=303)


def change_archive(conn, kind, account_id, action, reason, actor_id, target):
    from features.access import insert_audit

    ensure_archive(conn)
    archiving = action == "archive"
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if kind == "client":
        conn.execute("UPDATE clients SET deleted_at = ? WHERE client_id = ?", (stamp if archiving else None, account_id))
    conn.execute("""INSERT INTO account_archive (kind, account_id, version, deleted_at, deleted_by, reason)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (kind, account_id) DO UPDATE SET version = excluded.version, deleted_at = excluded.deleted_at,
        deleted_by = excluded.deleted_by, reason = excluded.reason""",
        (kind, account_id, token_hex(16), stamp if archiving else None,
         actor_id if archiving else None, reason if archiving else None))
    # Record the event in the same transaction as the account change.
    detail = reason if archiving else target["full_name"]
    insert_audit(conn, stamp, "Admin", actor_id, f"{action.title()} {kind} #{account_id}", "OK",
                 "Clients" if kind == "client" else "Security", 303, detail)

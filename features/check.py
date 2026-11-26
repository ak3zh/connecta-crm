"""Database check – Almas (Data & Database).

1) Structure: for every table show its primary key, its foreign keys and how many rows it has.
2) Rules: for every column – NULL allowed or not, UNIQUE, CHECK (read live from the database).
3) Health: PRAGMA integrity_check (file is OK) and PRAGMA foreign_key_check (no orphan rows).
4) Proof: try to save BAD data – ids that do not exist, a wrong phone or email, price 0,
   duplicates, a hard delete, a new order for a deleted client. The database must reject
   every one of them, and ROLLBACK keeps the data unchanged.
5) Soft delete: a client is not removed, only marked (deleted_at = now). His orders and tasks
   (the history) stay, and he can be restored later. Only the Admin may delete and restore.
"""
import re
import sqlite3
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import db

bp = Blueprint("check", __name__)
NAV = [("check.check_page", "DB check")]

TABLES = ["users", "clients", "products", "orders", "order_items", "order_status_history", "tasks", "audit_log"]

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
     ["INSERT INTO orders VALUES (5001, 101, 2, '2026-11-17', '2026-11-18', 'New', 12500);"]),
    ("Delete", "Hard delete of a client who has orders", "ON DELETE RESTRICT",
     ["DELETE FROM clients WHERE client_id = 101;"]),
    ("Delete", "New order for a deleted client", "TRIGGER (soft delete)",
     ["UPDATE clients SET deleted_at = '2026-11-17 10:00' WHERE client_id = 104;",
      "INSERT INTO orders VALUES (6000, 104, 3, '2026-11-17', '2026-11-18', 'New', 9500);"]),
]

# Who may do what with the client data. Enforced by access.py (pages) and by the routes below.
RIGHTS = [
    ("Admin", "all clients", "yes", "yes", "soft delete + restore"),
    ("Manager", "only his clients' orders", "yes", "status of his orders", "no"),
    ("Warehouse", "no (only products)", "no", "stock only", "no"),
    ("Client", "only his own orders", "no", "no", "no"),
]


def table_structure(conn):
    rows = []
    for name in TABLES:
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
    for name in TABLES:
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


def try_bad_data(conn):
    """Run every bad SQL inside a transaction, catch the error, then ROLLBACK."""
    results = []
    for group, label, rule, steps in BAD_DATA:
        result = {"group": group, "label": label, "rule": rule, "sql": "\n".join(steps),
                  "rejected": False, "error": "saved – this is a problem!"}
        conn.execute("BEGIN")
        try:
            for sql in steps:
                conn.execute(sql)
        except sqlite3.IntegrityError as e:
            result.update(rejected=True, error=f"sqlite3.IntegrityError: {e}")
        finally:
            conn.execute("ROLLBACK")          # never change our data
        results.append(result)
    return results


@bp.route("/check", methods=["GET", "POST"])
def check_page():
    conn = db.connect()
    structure = table_structure(conn)
    rules = column_rules(conn)
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]       # "ok" = file is fine
    orphans = conn.execute("PRAGMA foreign_key_check").fetchall()          # empty = no orphan rows
    results = try_bad_data(conn) if request.method == "POST" else None
    clients = conn.execute("""SELECT c.client_id, c.full_name, c.deleted_at,
        (SELECT COUNT(*) FROM orders o WHERE o.client_id = c.client_id) AS orders,
        (SELECT COUNT(*) FROM tasks t WHERE t.client_id = c.client_id) AS tasks
        FROM clients c ORDER BY c.deleted_at IS NOT NULL, c.client_id""").fetchall()
    conn.close()
    return render_template("check.html", structure=structure, rules=rules, integrity=integrity,
                           orphans=orphans, results=results, groups=list(dict.fromkeys(b[0] for b in BAD_DATA)),
                           clients=clients, rights=RIGHTS)


def admin_only():
    """None if the Admin (or nobody: demo mode) is logged in, otherwise a redirect with a red message."""
    login = session.get("login")
    if login and login["role"] != "Admin":
        flash(f"Only the Admin can delete or restore a client. You are {login['role']}. Nothing was changed.", "error")
        return redirect(url_for("check.check_page") + "#delete")
    return None


@bp.route("/clients/<int:client_id>/delete", methods=["POST"])
def delete_client(client_id):
    refused = admin_only()
    if refused:
        return refused
    conn = db.connect()
    # Soft delete: the row stays, we only write WHEN it was deleted. Orders and tasks are kept.
    changed = conn.execute("UPDATE clients SET deleted_at = ? WHERE client_id = ? AND deleted_at IS NULL",
                           (datetime.now().strftime("%Y-%m-%d %H:%M"), client_id)).rowcount
    conn.close()
    if changed:
        flash(f"Client {client_id} deleted (soft delete: UPDATE clients SET deleted_at = now). "
              f"Orders and tasks are kept; the client can be restored.", "ok")
    else:
        flash(f"Client {client_id} does not exist or is already deleted.", "error")
    return redirect(url_for("check.check_page") + "#delete")


@bp.route("/clients/<int:client_id>/restore", methods=["POST"])
def restore_client(client_id):
    refused = admin_only()
    if refused:
        return refused
    conn = db.connect()
    changed = conn.execute("UPDATE clients SET deleted_at = NULL WHERE client_id = ? AND deleted_at IS NOT NULL",
                           (client_id,)).rowcount
    conn.close()
    if changed:
        flash(f"Client {client_id} restored (deleted_at = NULL). New orders and tasks are possible again.", "ok")
    else:
        flash(f"Client {client_id} does not exist or is not deleted.", "error")
    return redirect(url_for("check.check_page") + "#delete")

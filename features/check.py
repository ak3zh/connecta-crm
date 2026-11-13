"""Database check – Almas (Data & Database).

1) Structure: for every table show its primary key, its foreign keys and how many rows it has.
2) Rules: for every column – NULL allowed or not, UNIQUE, CHECK (read live from the database).
3) Health: PRAGMA integrity_check (file is OK) and PRAGMA foreign_key_check (no orphan rows).
4) Proof: try to save rows that point to a primary key that does NOT exist.
   The FOREIGN KEY rule must reject them, and ROLLBACK keeps the data unchanged.
5) Delete a client: a client who still has orders or tasks cannot be deleted (ON DELETE RESTRICT).
   Only the Admin may delete; a client and a manager have limited rights (table of rights below).
"""
import re
import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import db

bp = Blueprint("check", __name__)
NAV = [("check.check_page", "DB check")]

TABLES = ["users", "clients", "products", "orders", "order_items", "tasks", "audit_log"]

# Rows that point to ids that do not exist (order 9999, product 99, client 777, manager 99)
BAD_ROWS = [
    ("order_items → orders", "INSERT INTO order_items VALUES (100, 9999, 1, 1, 12500);"),
    ("order_items → products", "INSERT INTO order_items VALUES (100, 5001, 99, 1, 12500);"),
    ("tasks → clients", "INSERT INTO tasks VALUES (100, 777, 2, 'Call nobody', '2026-11-05 10:00', 'Open');"),
    ("clients → users", "INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
                        "VALUES (200, 'No manager', '+77019999999', 99, '2026-11-04');"),
]

# Who may do what with the client data. Enforced by access.py (pages) and by delete_client below.
RIGHTS = [
    ("Admin", "all clients", "yes", "yes", "yes (only without orders and tasks)"),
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


def try_bad_rows(conn):
    results = []
    for label, sql in BAD_ROWS:
        conn.execute("BEGIN")
        try:
            conn.execute(sql)
            results.append({"label": label, "sql": sql, "rejected": False, "error": "saved – this is a problem!"})
        except sqlite3.IntegrityError as e:
            results.append({"label": label, "sql": sql, "rejected": True, "error": f"sqlite3.IntegrityError: {e}"})
        finally:
            conn.execute("ROLLBACK")          # never change our data
    return results


@bp.route("/check", methods=["GET", "POST"])
def check_page():
    conn = db.connect()
    structure = table_structure(conn)
    rules = column_rules(conn)
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]       # "ok" = file is fine
    orphans = conn.execute("PRAGMA foreign_key_check").fetchall()          # empty = no orphan rows
    results = try_bad_rows(conn) if request.method == "POST" else None
    clients = conn.execute("""SELECT c.client_id, c.full_name,
        (SELECT COUNT(*) FROM orders o WHERE o.client_id = c.client_id) AS orders,
        (SELECT COUNT(*) FROM tasks t WHERE t.client_id = c.client_id) AS tasks
        FROM clients c ORDER BY c.client_id""").fetchall()
    conn.close()
    return render_template("check.html", structure=structure, rules=rules, integrity=integrity,
                           orphans=orphans, results=results, clients=clients, rights=RIGHTS)


@bp.route("/clients/<int:client_id>/delete", methods=["POST"])
def delete_client(client_id):
    login = session.get("login")
    if login and login["role"] != "Admin":
        flash(f"Only the Admin can delete a client. You are {login['role']}. Nothing was deleted.", "error")
        return redirect(url_for("check.check_page") + "#delete")
    conn = db.connect()
    try:
        # ON DELETE RESTRICT: if ORDERS or TASKS still point to this client, the database refuses
        deleted = conn.execute("DELETE FROM clients WHERE client_id = ?", (client_id,)).rowcount
        if deleted:
            flash(f"Client {client_id} deleted (no orders and no tasks were linked to it).", "ok")
        else:
            flash(f"Client {client_id} does not exist.", "error")
    except sqlite3.IntegrityError as e:
        flash(f"FOREIGN KEY rule (ON DELETE RESTRICT): client {client_id} still has orders or tasks, "
              f"so it cannot be deleted. SQLite error: {e}. Nothing was deleted.", "error")
    finally:
        conn.close()
    return redirect(url_for("check.check_page") + "#delete")

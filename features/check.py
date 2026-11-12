"""Database check – Almas (Data & Database).

1) Structure: for every table show its primary key, its foreign keys and how many rows it has.
2) Health: PRAGMA integrity_check (file is OK) and PRAGMA foreign_key_check (no orphan rows).
3) Proof: try to save rows that point to a primary key that does NOT exist.
   The FOREIGN KEY rule must reject them, and ROLLBACK keeps the data unchanged.
"""
import sqlite3

from flask import Blueprint, render_template, request

import db

bp = Blueprint("check", __name__)
NAV = [("check.check_page", "DB check")]

TABLES = ["users", "clients", "products", "orders", "order_items", "tasks"]

# Rows that point to ids that do not exist (order 9999, product 99, client 777, manager 99)
BAD_ROWS = [
    ("order_items → orders", "INSERT INTO order_items VALUES (100, 9999, 1, 1, 12500);"),
    ("order_items → products", "INSERT INTO order_items VALUES (100, 5001, 99, 1, 12500);"),
    ("tasks → clients", "INSERT INTO tasks VALUES (100, 777, 2, 'Call nobody', '2026-11-05 10:00', 'Open');"),
    ("clients → users", "INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
                        "VALUES (200, 'No manager', '+77019999999', 99, '2026-11-04');"),
]


def table_structure(conn):
    rows = []
    for name in TABLES:
        pk = [c["name"] for c in conn.execute(f"PRAGMA table_info({name})") if c["pk"]]
        fks = [f'{fk["from"]} → {fk["table"]}.{fk["to"]}' for fk in conn.execute(f"PRAGMA foreign_key_list({name})")]
        total = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        rows.append({"table": name, "pk": ", ".join(pk), "fks": list(reversed(fks)), "rows": total})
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
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]       # "ok" = file is fine
    orphans = conn.execute("PRAGMA foreign_key_check").fetchall()          # empty = no orphan rows
    results = try_bad_rows(conn) if request.method == "POST" else None
    conn.close()
    return render_template("check.html", structure=structure, integrity=integrity,
                           orphans=orphans, results=results)

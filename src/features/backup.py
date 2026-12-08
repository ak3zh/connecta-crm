"""Backups – Dias (Architecture & Security).

A backup is ONE .sql file with every row of every table (INSERT INTO ... VALUES ...).
The same file works for SQLite and PostgreSQL, so it is also the way to MOVE the data:
make a backup on SQLite (the demo) -> set DATABASE_URL (the cloud PostgreSQL) -> restore it there.

Backups page (/backups, only the Admin):
  - which database is used now (SQLite file or PostgreSQL server) and how many rows each table has;
  - "Make a backup now", the list of backups (date, size), download, restore;
  - restore builds the database again from the schema file and puts the rows of the backup back,
    in ONE go: if something fails, the old database stays (SQLite: a new file replaces the old one only
    at the end; PostgreSQL: everything inside one transaction).
Backups go to the folder backups/ (or BACKUP_DIR in .env, for example a folder that syncs to the cloud).
The newest KEEP backups are kept, older ones are deleted.

Automatic backup (every night, without the site), for example with cron or the Windows Task Scheduler:
    cd src && ../.venv/bin/python -m features.backup              -> makes one backup
    cd src && ../.venv/bin/python -m features.backup restore FILE -> puts a backup back
"""
import os
import re
import sqlite3
import sys
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, session, url_for

import db

bp = Blueprint("backup", __name__)
NAV = [("backup.page", "Backups")]

PAGES = {"backup.page", "backup.make", "backup.download", "backup.restore"}
try:
    from features import access
    access.MANAGER_CLOSED.update(PAGES)
except ImportError:
    pass

HERE = db.ROOT                                      # the project folder (backups/ is next to src/)
KEEP = 30
# The order of the tables: a row comes after the rows it points to (FOREIGN KEY)
TABLES = ["businesses", "users", "business_members", "clients", "suppliers", "products", "orders", "order_items", "payments", "order_status_history", "tasks",
          "task_dependencies", "password_resets", "account_tokens", "account_archive", "audit_log"]
NAME = re.compile(r"^connecta_\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d(_\d+)?\.sql$")   # only our own files can be opened


def folder():
    path = os.environ.get("BACKUP_DIR") or os.path.join(HERE, "backups")
    os.makedirs(path, exist_ok=True)
    return path


def is_admin():
    login = session.get("login")
    return bool(login and login.get("kind") == "user" and login.get("role") == "Admin")


@bp.before_app_request
def only_admin():
    if request.endpoint in PAGES and not is_admin():
        abort(403)


def sql_value(value):
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("'", "''") + "'"


def existing(conn):
    names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    return [t for t in TABLES if t in names]


def dump(conn):
    """The backup text: a header and one INSERT per row."""
    lines = [f"-- Connecta CRM backup {datetime.now():%Y-%m-%d %H:%M:%S}",
             f"-- from {db.database_name()}; restore: Backups page or python -m features.backup restore FILE"]
    total = 0
    for table in existing(conn):
        cursor = conn.execute(f"SELECT * FROM {table}")
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
        lines.append(f"-- {table}: {len(rows)} rows")
        for row in rows:
            lines.append(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(sql_value(v) for v in row)});")
        total += len(rows)
    return "\n".join(lines) + "\n", total


def make_backup():
    """Write a new backup file; returns (path, number of rows). Old backups over KEEP are deleted."""
    conn = db.connect()
    try:
        text, total = dump(conn)
    finally:
        conn.close()
    base = os.path.join(folder(), f"connecta_{datetime.now():%Y-%m-%d_%H-%M-%S}")
    path, n = base + ".sql", 1
    while os.path.exists(path):                         # two backups in the same second: _2, _3 ...
        n += 1
        path = f"{base}_{n}.sql"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    for old in backups()[KEEP:]:
        os.remove(os.path.join(folder(), old["name"]))
    return path, total


def backups():
    files = sorted((n for n in os.listdir(folder()) if NAME.match(n)),
                   key=lambda n: os.path.getmtime(os.path.join(folder(), n)), reverse=True)
    result = []
    for name in files:
        path = os.path.join(folder(), name)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        result.append({"name": name, "size": os.path.getsize(path), "rows": text.count("\nINSERT INTO "),
                       "source": (re.search(r"^-- from (.+?);", text, re.M) or [None, "?"])[1]})
    return result


def inserts(text):
    return [line[:-1] for line in text.splitlines() if line.startswith("INSERT INTO ") and line.endswith(");")]


def schema_parts(script, postgres):
    """The schema without its sample rows, in two parts: (functions + tables) first, the rest
    (triggers, indexes, views) after the data – so a trigger does not reject an old row of the backup."""
    if postgres:
        import db_pg
        statements = db_pg.statements(script)
    else:
        memory = sqlite3.connect(":memory:")
        memory.executescript(script)
        statements = [row[0] for row in memory.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY rowid")]
        memory.close()
    statements = [s for s in statements if not re.match(r"\s*(INSERT|UPDATE|DELETE)\b", s, re.I)]
    # ALTER TABLE ... ADD COLUMN (PostgreSQL, the PURCHASES part) is the shape of a table too: before the data
    first = [s for s in statements if re.match(r"\s*(CREATE\s+(TABLE|FUNCTION|AGGREGATE)|ALTER\s+TABLE)\b", s, re.I)]
    return first, [s for s in statements if s not in first]


def old_backup_rows(rows):
    """A backup made before Database 2.9 has no businesses: everything goes to business 1,
    and every employee works there with his old role."""
    if any(r.startswith("INSERT INTO businesses ") for r in rows):
        return rows
    return (["INSERT INTO businesses (business_id, name, created_at) VALUES (1, 'Connecta Wholesale', '2026-09-01 09:00')"]
            + rows
            + ["INSERT INTO business_members (business_id, user_id, role) SELECT 1, user_id, "
               "CASE role WHEN 'User' THEN 'Manager' ELSE role END FROM users"])


def restore(text):
    """Build the database again and put the rows of the backup back. Returns the number of rows.
    A backup made before PAYMENTS existed: its paid orders get one payment of their total (db.fill_payments)."""
    n = restore_rows(text)
    conn = db.connect()
    try:
        db.fill_payments(conn)
    finally:
        conn.close()
    return n


def restore_rows(text):
    rows = old_backup_rows(inserts(text))
    if db.using_postgres():
        import db_pg
        with open(db.PG_SQL_FILE, encoding="utf-8") as f:
            script = f.read()
        first, rest = schema_parts(script, True)
        conn = db_pg.Connection(db.DATABASE_URL)
        try:
            conn.execute_raw("BEGIN")                     # all or nothing: an error leaves the old database
            conn.execute_raw("DROP SCHEMA IF EXISTS public CASCADE")
            conn.execute_raw("CREATE SCHEMA public")
            for statement in first + rows + rest:
                conn.execute_raw(statement)
            conn.execute_raw("CREATE TABLE schema_catalog (type TEXT, name TEXT, tbl_name TEXT, sql TEXT)")
            for row in db_pg.catalog_rows(script):
                conn.raw.execute("INSERT INTO schema_catalog VALUES ($1, $2, $3, $4)", row)
            conn.execute_raw("COMMIT")
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return len(inserts(text))
    with open(db.SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    first, rest = schema_parts(script, False)
    new_path = db.DB_PATH + ".restore"
    if os.path.exists(new_path):
        os.remove(new_path)
    conn = sqlite3.connect(new_path, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN")
        for statement in first + rows + rest:
            conn.execute(statement)
        conn.execute("COMMIT")
    except Exception:
        conn.close()
        os.remove(new_path)
        raise
    conn.close()
    os.replace(new_path, db.DB_PATH)                    # only now the old file is replaced
    return len(inserts(text))


# ----- the page -----

@bp.route("/backups")
def page():
    conn = db.connect()
    counts = [(t, conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in existing(conn)]
    conn.close()
    return render_template("backups.html", database=db.database_name(), postgres=db.using_postgres(),
                           counts=counts, files=backups(), folder=folder(), keep=KEEP)


@bp.route("/backups/make", methods=["POST"])
def make():
    path, total = make_backup()
    flash(f"Backup saved: {os.path.basename(path)} ({total} rows).", "ok")
    return redirect(url_for("backup.page"))


@bp.route("/backups/<name>")
def download(name):
    if not NAME.match(name) or not os.path.exists(os.path.join(folder(), name)):
        abort(404)
    return send_file(os.path.join(folder(), name), as_attachment=True, mimetype="application/sql")


def restore_page(name):
    if not NAME.match(name) or not os.path.exists(os.path.join(folder(), name)):
        abort(404)
    if request.form.get("confirm") != "RESTORE":
        flash("Type RESTORE to confirm: all data made after this backup will be lost.", "error")
        return redirect(url_for("backup.page"))
    safety, _ = make_backup()                           # first a backup of NOW, so a wrong restore can be undone
    with open(os.path.join(folder(), name), encoding="utf-8") as f:
        text = f.read()
    try:
        total = restore(text)
    except (sqlite3.Error, OSError) as e:
        flash(f"Restore failed, nothing was changed: {e}", "error")
        return redirect(url_for("backup.page"))
    session.pop("login", None)                          # the accounts may be different now: log in again
    flash(f"Restored {name}: {total} rows. The data before it is in {os.path.basename(safety)}. Log in again.", "ok")
    return redirect(url_for("login.login_page"))


bp.add_url_rule("/backups/<name>/restore", "restore", restore_page, methods=["POST"])


if __name__ == "__main__":                              # python -m features.backup [restore FILE]
    if len(sys.argv) == 3 and sys.argv[1] == "restore":
        with open(sys.argv[2], encoding="utf-8") as f:
            print(f"Restored {restore(f.read())} rows into {db.database_name()}.")
    else:
        db.ensure_db()
        made, rows = make_backup()
        print(f"Backup of {db.database_name()}: {made} ({rows} rows)")

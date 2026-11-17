"""Database helpers for Connecta CRM.

connect()          - normal connection (foreign keys ON)
connect_readonly() - read-only connection for the live SQL box
reset_db()         - delete connecta.db and rebuild it from connecta_crm.sql
"""
import os
import sqlite3
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
SQL_FILE = os.path.join(HERE, "connecta_crm.sql")   # source of truth: schema + sample data
DB_PATH = os.path.join(HERE, "connecta.db")         # tests change this to a temp file


def connect():
    """Open the database. isolation_level=None means WE write BEGIN / COMMIT / ROLLBACK."""
    conn = sqlite3.connect(DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row                   # rows can be read like dicts: row["phone"]
    conn.execute("PRAGMA foreign_keys = ON;")        # SQLite has foreign keys OFF by default
    return conn


def connect_readonly():
    """Open the database in read-only mode (file:connecta.db?mode=ro). Any write fails."""
    uri = "file:" + quote(DB_PATH) + "?mode=ro"     # quote() makes spaces in the path safe
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def reset_db():
    """Rebuild connecta.db from connecta_crm.sql (all demo changes are lost)."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    with open(SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    conn = connect()
    conn.executescript(script)
    conn.close()


def ensure_db():
    """Create connecta.db if it does not exist yet, or rebuild it if it was made from an OLD connecta_crm.sql
    (the newest part is the soft delete trigger, version 2.2)."""
    if os.path.exists(DB_PATH):
        conn = connect()
        is_new = conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name = 'no_new_order_for_deleted_client'").fetchone()[0] == 1
        conn.close()
        if is_new:
            return
    reset_db()

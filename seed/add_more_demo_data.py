"""Add the bigger demo data (seed/more_demo_data.sql) to a database that is ALREADY in use – e.g. the working site –
without building it again: changed passwords and everything made on the site stay as they are.

    python seed/add_more_demo_data.py                  (run from the project folder; SQLite or DATABASE_URL from .env)
    python seed/add_more_demo_data.py --demo-passwords (a local copy: new employees keep the password demo1234)
    python seed/add_more_demo_data.py --bins           (data added before CLIENTS.bin existed: fill in the demo BINs)
    python seed/add_more_demo_data.py --debts          (client debts: add the demo orders on credit, seed/demo_debts.sql)
    python seed/add_more_demo_data.py --purchases      (suppliers, cost prices, VAT payers: the sample part of
                                                        connecta_crm.sql + seed/demo_purchases.sql)

- It stops and changes nothing if any id of the new data is already used (e.g. it was added before).
- SQLite: a copy of connecta.db is saved first (connecta.db.before_more_demo_data).
- Everything is added in ONE transaction: one error -> nothing is added.
- On the working site the new employees get a long random password that nobody knows (the demo password
  demo1234 is public in README); the owner sees business 3 anyway, and a password can be set with "Forgot password"."""
import os
import re
import secrets
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import db  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

# table -> (id column, first id, last id) of the new rows in more_demo_data.sql
NEW_IDS = {
    "businesses": ("business_id", 3, 3),
    "users": ("user_id", 11, 15),
    "clients": ("client_id", 201, 250),
    "products": ("product_id", 101, 160),
    "orders": ("order_id", 6001, 6150),
    "order_items": ("order_item_id", 1001, 1999),
    "order_status_history": ("history_id", 1001, 1999),
    "tasks": ("task_id", 101, 199),
}
NEW_STAFF = (11, 12, 13, 14, 15)


def statements(script):
    """The file has only INSERTs; ; ends a statement (no ; inside the texts), -- lines are comments."""
    lines = [line for line in script.splitlines() if not line.lstrip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";\n") if s.strip().rstrip(";")]


def used_ids(conn):
    """Ids of the new data that the database already has, e.g. ['clients 201'] (empty list = free to add)."""
    found = []
    for table, (column, first, last) in NEW_IDS.items():
        for row in conn.execute(f"SELECT {column} FROM {table} WHERE {column} BETWEEN ? AND ? ORDER BY 1 LIMIT 3",
                                (first, last)).fetchall():
            found.append(f"{table} {row[0]}")
    for email in ("aliya@example.kz", "marat@example.kz", "saule@example.kz", "daniyar@example.kz", "bolat@example.kz"):
        if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            found.append(f"users {email}")
    return found


def add(demo_passwords=False, backup=True):
    """Add the data. Returns the number of statements run; raises SystemExit with a message if it cannot."""
    with open(db.MORE_SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    conn = db.connect()
    try:
        taken = used_ids(conn)
        if taken:
            raise SystemExit("Nothing added: these ids are already used – " + ", ".join(taken[:6]) +
                             ". The bigger demo data is probably there already.")
        if backup and not db.using_postgres() and os.path.exists(db.DB_PATH):
            shutil.copy2(db.DB_PATH, db.DB_PATH + ".before_more_demo_data")
        parts = statements(script)
        run = getattr(conn, "execute_raw", conn.execute)     # PostgreSQL: the SQL exactly as written
        conn.execute("BEGIN")                                 # connect() works without automatic transactions
        for sql in parts:
            run(sql)
        if not demo_passwords:
            for user_id in NEW_STAFF:
                conn.execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                             (generate_password_hash(secrets.token_urlsafe(32)), user_id))
        conn.commit()
        return len(parts)
    except SystemExit:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def demo_bins():
    """(client_id, bin) of the demo companies: from connecta_crm.sql (UPDATE ... SET bin) and more_demo_data.sql."""
    pairs = []
    with open(os.path.join(ROOT, "seed", "connecta_crm.sql"), encoding="utf-8") as f:
        pairs += [(int(c), b) for b, c in re.findall(r"UPDATE clients SET bin = '(\d{12})' WHERE client_id = (\d+);", f.read())]
    with open(db.MORE_SQL_FILE, encoding="utf-8") as f:
        pairs += [(int(c), b) for c, b in re.findall(r"^ \((\d+), .*, '(\d{12})'\)[,;]$", f.read(), flags=re.M)]
    return pairs


def add_bins():
    """Fill in CLIENTS.bin of the demo companies where it is still empty (nothing else changes). Returns how many."""
    db.add_new_columns()                                      # the column and its CHECK rule, if not there yet
    conn = db.connect()
    try:
        conn.execute("BEGIN")
        changed = sum(conn.execute("UPDATE clients SET bin = ? WHERE client_id = ? AND bin IS NULL", (b, c)).rowcount
                      for c, b in demo_bins())
        conn.commit()
        return changed
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ids of seed/demo_debts.sql (orders on credit)
DEBT_IDS = {
    "orders": ("order_id", 7001, 7099),
    "order_items": ("order_item_id", 3001, 3999),
    "order_status_history": ("history_id", 3001, 3999),
    "payments": ("payment_id", 9001, 9999),
}


def add_debts():
    """Add the demo orders delivered on credit (seed/demo_debts.sql) to a database in use, in ONE transaction.
    PAYMENTS is created first if needed (the old paid orders get their payment). Returns the number of orders."""
    db.add_new_columns()
    with open(db.DEBTS_SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    conn = db.connect()
    try:
        taken = [f"{table} {row[0]}" for table, (column, first, last) in DEBT_IDS.items()
                 for row in conn.execute(f"SELECT {column} FROM {table} WHERE {column} BETWEEN ? AND ? LIMIT 3",
                                         (first, last)).fetchall()]
        if taken:
            raise SystemExit("Nothing added: these ids are already used – " + ", ".join(taken[:6]) +
                             ". The demo orders on credit are probably there already.")
        run = getattr(conn, "execute_raw", conn.execute)
        conn.execute("BEGIN")
        for sql in statements(script):
            run(sql)
        conn.commit()
        return len(re.findall(r"^ \(70\d\d, ", script.split("INSERT INTO order_items")[0], flags=re.M))
    except SystemExit:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_purchases():
    """Suppliers, cost prices and VAT payers (Database 3.0) for a database in use, in ONE transaction: the sample part
    of connecta_crm.sql ("-- PURCHASE DEMO begin ... end") and seed/demo_purchases.sql (when products 101-160 are there).
    SUPPLIERS is created first if needed. Returns the number of suppliers added."""
    db.add_new_columns()
    with open(db.SQL_FILE, encoding="utf-8") as f:
        schema = f.read()
    start = schema.index("-- PURCHASE DEMO begin")
    script = schema[start:schema.index("-- PURCHASE DEMO end", start)]
    conn = db.connect()
    try:
        if conn.execute("SELECT COUNT(*) FROM suppliers WHERE supplier_id BETWEEN 1 AND 99").fetchone()[0]:
            raise SystemExit("Nothing added: the demo suppliers are there already.")
        if conn.execute("SELECT COUNT(*) FROM products WHERE product_id BETWEEN 101 AND 160").fetchone()[0] \
                and os.path.exists(db.PURCHASES_SQL_FILE):
            with open(db.PURCHASES_SQL_FILE, encoding="utf-8") as f:
                script += "\n" + f.read()
        run = getattr(conn, "execute_raw", conn.execute)
        conn.execute("BEGIN")
        for sql in statements(script):
            run(sql)
        conn.commit()
        return conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
    except SystemExit:
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    if "--purchases" in sys.argv:
        print(f"ok: {add_purchases()} suppliers; cost prices and VAT payers filled in")
        sys.exit()
    if "--debts" in sys.argv:
        print(f"ok: {add_debts()} demo orders on credit added (Client debts page)")
        sys.exit()
    if "--bins" in sys.argv:
        print(f"ok: BIN filled in for {add_bins()} demo companies")
        sys.exit()
    n = add(demo_passwords="--demo-passwords" in sys.argv)
    conn = db.connect()
    counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("businesses", "clients", "products",
                                                                                   "orders", "tasks")}
    conn.close()
    print(f"ok: {n} INSERT statements; now in the database: " + ", ".join(f"{k} {v}" for k, v in counts.items()))

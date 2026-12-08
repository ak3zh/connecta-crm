"""PostgreSQL for Connecta CRM – Dias (Architecture & Security).

The pages of the team are written for SQLite (sqlite3). This file lets the SAME pages work on a real
PostgreSQL server (Neon / Supabase / own server) without changing them:
  - "?" in the SQL becomes $1, $2 ... (the PostgreSQL way of passing values – still no SQL injection);
  - rows can be read like in sqlite3: row["phone"] and row[0];
  - LIKE becomes ILIKE (SQLite LIKE ignores upper/lower case), GLOB becomes SIMILAR TO, group_concat -> string_agg;
  - PRAGMA table_info / foreign_key_list / index_list and sqlite_master are answered from the PostgreSQL catalog;
  - an error of a database rule comes back as sqlite3.IntegrityError with the same words as in SQLite
    ("CHECK constraint failed: stock_quantity >= 0", "UNIQUE constraint failed: clients.phone", the trigger text),
    so every "except sqlite3.IntegrityError" of the team keeps working.
db.connect() uses this file only when DATABASE_URL is set (see db.py).
"""
import os
import re
import sqlite3
import psycopg
from psycopg import errors
from psycopg.adapt import Loader

# CHECK rules whose PostgreSQL form looks different from the SQLite one: show the SQLite words
CHECK_TEXT = {
    "users_email_check": "email LIKE '_%@_%._%'",
    "clients_email_check": "email LIKE '_%@_%._%'",
    "clients_phone_check": "phone GLOB '+7[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'",
    "users_phone_check": "phone GLOB '+7[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'",
    "products_barcode_check": "length(barcode) = 13 AND barcode NOT GLOB '*[^0-9]*'",
    "clients_bin_check": "clients_bin_check",           # the same words as SQLite: the name of the rule (kz.py)
}
_checks = {}                                   # constraint name -> its rule, read once from the catalog


class Row(tuple):
    """A row like sqlite3.Row: row[0], row["name"], row.keys(), dict(zip(row.keys(), row))."""
    def __new__(cls, values, names):
        row = super().__new__(cls, values)
        row._names = names
        return row

    def __getitem__(self, key):
        if isinstance(key, str):
            if key not in self._names:
                raise IndexError("No item with that key")      # the same error as sqlite3.Row
            return tuple.__getitem__(self, self._names.index(key))
        return tuple.__getitem__(self, key)

    def keys(self):
        return list(self._names)


def row_factory(cursor):
    names = [c.name for c in cursor.description] if cursor.description else []
    return lambda values: Row(values, names)


class NumberLoader(Loader):
    """DECIMAL 12500.00 -> 12500 (an int, like SQLite); 0.5 stays 0.5."""
    def load(self, data):
        value = float(bytes(data).decode())
        return int(value) if value.is_integer() else value


class TextLoader(Loader):
    """DATE and TIMESTAMP come back as text '2026-10-12' / '2026-10-12 10:05:00', like SQLite stores them."""
    def load(self, data):
        return bytes(data).decode()


# ---------- turning the SQLite SQL of the pages into PostgreSQL SQL ----------

def split_quoted(sql):
    """Split into (is_quoted, part): rewriting happens only OUTSIDE '...' and "..." texts."""
    parts, i, start = [], 0, 0
    while i < len(sql):
        if sql[i] in "'\"":
            quote = sql[i]
            parts.append((False, sql[start:i]))
            j = i + 1
            while j < len(sql):
                if sql[j] == quote and sql[j + 1:j + 2] == quote:
                    j += 2
                elif sql[j] == quote:
                    break
                else:
                    j += 1
            parts.append((True, sql[i:j + 1]))
            i = start = j + 1
        else:
            i += 1
    parts.append((False, sql[start:]))
    return parts


def translate(sql):
    out, n = [], 0
    for quoted, part in split_quoted(sql):
        if not quoted:
            part = re.sub(r"\bsqlite_master\b", "schema_catalog", part)
            part = re.sub(r"\bgroup_concat\s*\(", "string_agg(", part, flags=re.I)
            part = re.sub(r"\bNOT\s+INDEXED\b", "", part, flags=re.I)
            part = re.sub(r"\bLIKE\b", "ILIKE", part)
            part = re.sub(r"\bBEGIN\s+(IMMEDIATE|DEFERRED|EXCLUSIVE)\b", "BEGIN", part, flags=re.I)
            part = re.sub(r"([\w.]+)\s+COLLATE\s+NOCASE\b", r"lower(\1)", part, flags=re.I)
            part = re.sub(r"\bGLOB\s+\?", "SIMILAR TO glob_to_similar(?)", part)
            while "?" in part:
                n += 1
                part = part.replace("?", f"${n}", 1)
        out.append(part)
    return "".join(out)


PRAGMAS = {
    "table_info": """SELECT a.attnum - 1 AS cid, a.attname AS name,
        upper(replace(replace(format_type(a.atttypid, a.atttypmod), 'character varying', 'varchar'),
              ' without time zone', '')) AS type,
        a.attnotnull::int AS notnull, NULL AS dflt_value, COALESCE(array_position(pk.conkey, a.attnum), 0) AS pk
        FROM pg_attribute a LEFT JOIN pg_constraint pk ON pk.conrelid = a.attrelid AND pk.contype = 'p'
        WHERE a.attrelid = $1::regclass AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum""",
    "foreign_key_list": """SELECT row_number() OVER () - 1 AS id, 0 AS seq, cf.relname AS "table",
        a.attname AS "from", af.attname AS "to", 'NO ACTION' AS on_update,
        CASE c.confdeltype WHEN 'r' THEN 'RESTRICT' WHEN 'c' THEN 'CASCADE' WHEN 'n' THEN 'SET NULL'
             ELSE 'NO ACTION' END AS on_delete, 'NONE' AS match
        FROM pg_constraint c JOIN pg_class cf ON cf.oid = c.confrelid
        JOIN pg_attribute a  ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1]
        JOIN pg_attribute af ON af.attrelid = c.confrelid AND af.attnum = c.confkey[1]
        WHERE c.conrelid = $1::regclass AND c.contype = 'f' ORDER BY c.oid DESC""",
    "index_list": """SELECT 0 AS seq, i.relname AS name, x.indisunique::int AS "unique",
        CASE WHEN x.indisprimary THEN 'pk' WHEN con.contype = 'u' THEN 'u' ELSE 'c' END AS origin, 0 AS partial
        FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid
        LEFT JOIN pg_constraint con ON con.conindid = x.indexrelid AND con.contype IN ('u', 'p')
        WHERE x.indrelid = $1::regclass ORDER BY i.relname""",
    "index_info": """SELECT 0 AS seqno, a.attnum - 1 AS cid, a.attname AS name
        FROM pg_index x JOIN pg_attribute a ON a.attrelid = x.indrelid AND a.attnum = ANY(x.indkey)
        WHERE x.indexrelid = $1::regclass""",
    "integrity_check": "SELECT 'ok' AS integrity_check",          # PostgreSQL checks its files itself
    "foreign_key_check": "SELECT NULL AS \"table\" WHERE false",  # PostgreSQL never keeps an orphan row
    "foreign_keys": "SELECT 1",                                   # foreign keys are always ON in PostgreSQL
}


def pragma(sql):
    found = re.match(r'\s*PRAGMA\s+(\w+)\s*(?:=\s*\w+)?\s*(?:\(\s*"?(\w+)"?\s*\))?\s*;?\s*$', sql, re.I)
    if not found or found.group(1).lower() not in PRAGMAS:
        return None
    return PRAGMAS[found.group(1).lower()], ([found.group(2)] if found.group(2) else None)


# ---------- errors in the SQLite words ----------

SQLITE_SQL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "seed", "connecta_crm.sql")


def sqlite_checks():
    """{table: [CHECK texts]} from connecta_crm.sql – the words SQLite shows when a rule fails."""
    with open(SQLITE_SQL, encoding="utf-8") as f:
        script = f.read()
    found = {}
    for create in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", script, re.S):
        body = re.sub(r"--[^\n]*", "", create.group(2))
        checks = []
        for m in re.finditer(r"CHECK\s*\(", body):
            depth, end = 1, m.end()
            while depth:
                depth += {"(": 1, ")": -1}.get(body[end], 0)
                end += 1
            checks.append(" ".join(body[m.end():end - 1].split()))
        found[create.group(1)] = checks
    return found


def rule_of(constraint, url):
    """The SQLite text of a CHECK rule: the same table and the same columns (e.g. "price > 0")."""
    if constraint in CHECK_TEXT:
        return CHECK_TEXT[constraint]
    if not _checks:
        texts = sqlite_checks()
        with psycopg.connect(url, autocommit=True) as conn:
            columns_of = {}
            for table, column in conn.execute("SELECT table_name, column_name FROM information_schema.columns "
                                              "WHERE table_schema = 'public'"):
                columns_of.setdefault(table, set()).add(column)
            for name, table, columns in conn.execute(
                    "SELECT c.conname, t.relname, array(SELECT a.attname::text FROM pg_attribute a "
                    "WHERE a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)) "
                    "FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid WHERE c.contype = 'c'"):
                for text in texts.get(table, []):
                    used = set(re.findall(r"\b\w+\b", text)) & columns_of.get(table, set())
                    if used == set(columns):
                        _checks[name] = text
                        break
    return _checks.get(constraint, constraint or "")


def as_sqlite_error(error, url):
    d = error.diag
    if isinstance(error, errors.CheckViolation):
        return sqlite3.IntegrityError(f"CHECK constraint failed: {rule_of(d.constraint_name, url)}")
    if isinstance(error, errors.UniqueViolation):
        columns = re.search(r"Key \((.+?)\)=", d.message_detail or "")
        cols = ", ".join(f"{d.table_name}.{c.strip()}" for c in (columns.group(1).split(",") if columns else []))
        return sqlite3.IntegrityError(f"UNIQUE constraint failed: {cols}")
    if isinstance(error, errors.ForeignKeyViolation):
        return sqlite3.IntegrityError("FOREIGN KEY constraint failed")
    if isinstance(error, errors.NotNullViolation):
        return sqlite3.IntegrityError(f"NOT NULL constraint failed: {d.table_name}.{d.column_name}")
    if isinstance(error, (errors.RaiseException, psycopg.IntegrityError, psycopg.DataError)):
        return sqlite3.IntegrityError(d.message_primary or str(error))
    if isinstance(error, errors.ReadOnlySqlTransaction):
        return sqlite3.OperationalError("attempt to write a readonly database")
    return sqlite3.OperationalError(d.message_primary or str(error))


# ---------- the connection ----------

class Connection:
    """Looks like a sqlite3 connection with isolation_level=None: we write BEGIN / COMMIT / ROLLBACK ourselves."""
    is_postgres = True

    def __init__(self, url, readonly=False):
        self.url = url
        try:
            self.raw = psycopg.connect(url, autocommit=True, cursor_factory=psycopg.RawCursor,
                                       row_factory=row_factory, prepare_threshold=None, connect_timeout=10)
        except psycopg.OperationalError as e:
            raise sqlite3.OperationalError(f"PostgreSQL is not reachable: {e}") from None
        for oid_name in ("numeric",):
            self.raw.adapters.register_loader(oid_name, NumberLoader)
        for oid_name in ("date", "timestamp", "timestamptz", "time"):
            self.raw.adapters.register_loader(oid_name, TextLoader)
        if readonly:
            self.raw.execute("SET default_transaction_read_only = on")
        self.row_factory = None                   # sqlite3 code sets it; rows are always like sqlite3.Row here

    def execute(self, sql, params=()):
        special = pragma(sql)
        if special:
            sql, params = special
        else:
            sql = translate(sql)
            params = list(params) if params else None
        try:
            return self.raw.execute(sql, params)
        except psycopg.Error as e:
            raise as_sqlite_error(e, self.url) from None

    def executescript(self, script):
        for statement in statements(script):
            self.execute_raw(statement)

    def execute_raw(self, sql):
        """Run SQL exactly as written (no ? or LIKE changes): the schema file and the backups."""
        try:
            return self.raw.execute(sql)
        except psycopg.Error as e:
            raise as_sqlite_error(e, self.url) from None

    @property
    def in_transaction(self):
        return self.raw.info.transaction_status != psycopg.pq.TransactionStatus.IDLE

    def commit(self):
        if self.in_transaction:
            self.raw.execute("COMMIT")

    def rollback(self):
        if self.in_transaction:
            self.raw.execute("ROLLBACK")

    def close(self):
        self.raw.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def statements(script):
    """Split a .sql file into statements: ; ends a statement, but not inside '...', $$ ... $$ or a -- comment."""
    result, current, i, in_dollar = [], [], 0, False
    while i < len(script):
        two = script[i:i + 2]
        if not in_dollar and two == "--":
            end = script.find("\n", i)
            i = len(script) if end == -1 else end
            continue
        if two == "$$":
            in_dollar = not in_dollar
            current.append(two)
            i += 2
            continue
        ch = script[i]
        if not in_dollar and ch == "'":
            end = i + 1
            while end < len(script) and not (script[end] == "'" and script[end + 1:end + 2] != "'"):
                end += 2 if script[end:end + 2] == "''" else 1
            current.append(script[i:end + 1])
            i = end + 1
            continue
        if not in_dollar and ch == ";":
            text = "".join(current).strip()
            if text:
                result.append(text)
            current = []
        else:
            current.append(ch)
        i += 1
    text = "".join(current).strip()
    if text:
        result.append(text)
    return result


def catalog_rows(script):
    """(type, name, tbl_name, sql) for every CREATE TABLE / INDEX / VIEW / TRIGGER / FUNCTION of the file –
    the PostgreSQL copy of sqlite_master, so the pages can show the CREATE text."""
    rows = []
    for sql in statements(script):
        m = re.match(r"CREATE\s+(TABLE|INDEX|VIEW|TRIGGER|FUNCTION)\s+(\w+)", sql, re.I)
        if not m:
            continue
        kind, name = m.group(1).lower(), m.group(2)
        table = name
        on = re.search(r"\bON\s+(\w+)", sql) if kind in ("index", "trigger") else None
        if on:
            table = on.group(1)
        rows.append((kind, name, table, sql + ";"))
    return rows


def reset(url, sql_file, *more_files):
    """Delete everything in the PostgreSQL database and build it again from connecta_crm_pg.sql
    (and the bigger demo data more_demo_data.sql, demo_debts.sql, if given – plain INSERTs, the same files as for SQLite)."""
    with open(sql_file, encoding="utf-8") as f:
        script = f.read()
    conn = Connection(url)
    try:
        conn.execute_raw("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute_raw("CREATE SCHEMA public")
        conn.execute_raw("BEGIN")
        for statement in statements(script):
            conn.execute_raw(statement)
        for more_file in more_files:
            if more_file:
                with open(more_file, encoding="utf-8") as f:
                    for statement in statements(f.read()):
                        conn.execute_raw(statement)
        conn.execute_raw("CREATE TABLE schema_catalog (type TEXT, name TEXT, tbl_name TEXT, sql TEXT)")
        for row in catalog_rows(script):
            conn.raw.execute("INSERT INTO schema_catalog VALUES ($1, $2, $3, $4)", row)
        conn.execute_raw("COMMIT")
    finally:
        conn.close()
    _checks.clear()


def is_current(url, names):
    """True if the database already has the newest tables / views / triggers (else it must be built again).
    A trigger is not in pg_class, so pg_trigger is asked too (without it the database was rebuilt on every start)."""
    conn = Connection(url)
    try:
        found = conn.raw.execute("SELECT COUNT(DISTINCT name) FROM ("
                                 "SELECT relname AS name FROM pg_class WHERE relnamespace = 'public'::regnamespace "
                                 "UNION ALL SELECT t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
                                 "WHERE NOT t.tgisinternal AND c.relnamespace = 'public'::regnamespace) objects "
                                 "WHERE name = ANY($1)", (list(names),)).fetchone()[0]
        return found == len(names)
    finally:
        conn.close()


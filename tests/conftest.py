"""Shared test setup: every test gets its own temporary copy of the database.

The tests never touch the real database: they use a temp SQLite file, or – only when TEST_DATABASE_URL is set –
an EMPTY test PostgreSQL database (it is deleted and built again for every test):
    TEST_DATABASE_URL=postgresql://localhost/connecta_test .venv/bin/python -m pytest
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))   # the code is in src/
sys.path.insert(1, ROOT)                          # wsgi.py is in the project folder
import app as crm  # noqa: E402
import db  # noqa: E402

# The tests check the small sample data of connecta_crm.sql (4 clients, orders 5001-5004 ...);
# the bigger demo data (seed/more_demo_data.sql) has its own tests in tests/test_more_demo_data.py.
db.MORE_DEMO_DATA = False


@pytest.fixture(autouse=True)
def no_real_mail(tmp_path, monkeypatch):
    """The tests never send a real e-mail, even when .env has a Gmail account: no mail server,
    and every e-mail (order news ...) goes to a temporary outbox/ folder."""
    for name in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM", "SMTP_PORT", "SITE_URL", "NOTIFY_CLIENTS"):
        monkeypatch.delenv(name, raising=False)
    try:
        from features import mail
        monkeypatch.setattr(mail, "OUTBOX", str(tmp_path / "mail_outbox"))
        monkeypatch.setattr(mail, "RECENT", type(mail.RECENT)(maxlen=20))
    except ImportError:
        pass


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "connecta.db"))
    monkeypatch.setattr(db, "DATABASE_URL", os.environ.get("TEST_DATABASE_URL") or None)   # never the real DATABASE_URL
    db.reset_db()                      # fresh copy built from connecta_crm.sql
    crm.app.config["TESTING"] = True
    # The real site needs a login for every page (features/access.py, DEMO_MODE off).
    # Most checks test the logic of a page, so they run in demo mode; the access tests switch it off themselves.
    crm.app.config["DEMO_MODE"] = True
    try:                               # the request counter of clients (ban after 20 requests in 10 s) lives in memory:
        from features import access    # every test starts with an empty one, so many tests in a row are not "an attack"
        monkeypatch.setattr(access, "HITS", {})
        monkeypatch.setattr(access, "BANNED", {})
    except (ImportError, AttributeError):
        pass
    return crm.app.test_client()


ON_POSTGRES = bool(os.environ.get("TEST_DATABASE_URL"))
sqlite_only = pytest.mark.skipif(ON_POSTGRES, reason="shows SQLite itself (EXPLAIN QUERY PLAN, PRAGMA, file)")


def count(sql, *params):
    """One number from the database, e.g. count("SELECT COUNT(*) FROM tasks")."""
    conn = db.connect()
    value = conn.execute(sql, params).fetchone()[0]
    conn.close()
    return value

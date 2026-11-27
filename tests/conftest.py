"""Shared test setup: every test gets its own temporary copy of the database.

The tests never touch the real database: they use a temp SQLite file, or – only when TEST_DATABASE_URL is set –
an EMPTY test PostgreSQL database (it is deleted and built again for every test):
    TEST_DATABASE_URL=postgresql://localhost/connecta_test .venv/bin/python -m pytest
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as crm  # noqa: E402
import db  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "connecta.db"))
    monkeypatch.setattr(db, "DATABASE_URL", os.environ.get("TEST_DATABASE_URL") or None)   # never the real DATABASE_URL
    db.reset_db()                      # fresh copy built from connecta_crm.sql
    crm.app.config["TESTING"] = True
    # The real site needs a login for every page (features/access.py, DEMO_MODE off).
    # Most checks test the logic of a page, so they run in demo mode; the access tests switch it off themselves.
    crm.app.config["DEMO_MODE"] = True
    return crm.app.test_client()


ON_POSTGRES = bool(os.environ.get("TEST_DATABASE_URL"))
sqlite_only = pytest.mark.skipif(ON_POSTGRES, reason="shows SQLite itself (EXPLAIN QUERY PLAN, PRAGMA, file)")


def count(sql, *params):
    """One number from the database, e.g. count("SELECT COUNT(*) FROM tasks")."""
    conn = db.connect()
    value = conn.execute(sql, params).fetchone()[0]
    conn.close()
    return value

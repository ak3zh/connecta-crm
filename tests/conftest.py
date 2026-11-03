"""Shared test setup: every test gets its own temporary copy of the database."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as crm  # noqa: E402
import db  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "connecta.db"))
    db.reset_db()                      # fresh copy built from connecta_crm.sql
    crm.app.config["TESTING"] = True
    return crm.app.test_client()


def count(sql, *params):
    """One number from the database, e.g. count("SELECT COUNT(*) FROM tasks")."""
    conn = db.connect()
    value = conn.execute(sql, params).fetchone()[0]
    conn.close()
    return value

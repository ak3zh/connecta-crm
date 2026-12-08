"""Checks for Database check (Almas): structure, rules, bad data is always rejected, soft delete."""
import re
import sqlite3
from contextlib import closing

import pytest

import db
from conftest import count, sqlite_only

ADMIN = {"kind": "user", "id": 1, "name": "Aida Owner", "role": "Admin"}
MANAGER = {"kind": "user", "id": 2, "name": "Dana Manager", "role": "Manager"}


def log_in(client, who):
    with client.session_transaction() as s:
        s["login"] = who


def deleted(client_id):
    return count("SELECT deleted_at IS NOT NULL FROM clients WHERE client_id = ?", client_id)


def test_structure_and_health(client):
    log_in(client, ADMIN)
    page = client.get("/check").get_data(as_text=True)
    for pk in ["user_id", "client_id", "product_id", "order_id", "order_item_id", "task_id", "history_id"]:
        assert f"<code>{pk}</code>" in page, pk                      # every table has its primary key
    assert "order_id → orders.order_id" in page                    # a foreign key is shown
    assert "no orphan rows" in page and ">ok<" in page


@sqlite_only                     # checks SQLite text of the rules (GLOB, trigger syntax)
def test_column_rules_are_shown(client):
    log_in(client, ADMIN)
    page = client.get("/check").get_data(as_text=True)
    assert "phone GLOB" in page and "email LIKE" in page and "price &gt; 0" in page   # CHECK rules
    assert "NULL allowed" in page and "UNIQUE" in page and "RESTRICT" in page


def test_all_bad_data_is_rejected(client):
    log_in(client, ADMIN)
    before = [count(f"SELECT COUNT(*) FROM {t}") for t in ["users", "clients", "products", "orders", "tasks"]]
    page = client.post("/check").get_data(as_text=True)
    assert page.count("Rejected ✓") == 15 and "NOT rejected" not in page and "15 of 15 rejected" in page
    for text in ["CHECK constraint failed: phone", "CHECK constraint failed: email", "CHECK constraint failed: price",
                 "UNIQUE constraint failed: clients.phone", "UNIQUE constraint failed: users.email",
                 "UNIQUE constraint failed: orders.order_id", "FOREIGN KEY constraint failed", "client is deleted"]:
        assert text in page, text
    # ROLLBACK: nothing was added or deleted, client 104 is still active
    after = [count(f"SELECT COUNT(*) FROM {t}") for t in ["users", "clients", "products", "orders", "tasks"]]
    assert before == after and deleted(104) == 0


def archive_form(client, url, reason=None):
    form = client.get(url).get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', form).group(1)
    data = {"csrf_token": token}
    if reason is not None:
        data["reason"] = reason
    return data


def test_client_archive_requires_reason_and_preserves_history(client):
    log_in(client, ADMIN)
    entry = client.post("/clients/101/delete")
    assert entry.status_code == 303
    url = entry.location
    assert client.post(url, data={"reason": "Duplicate"}).status_code == 403
    assert client.post(url, data=archive_form(client, url, "   ")).status_code == 400
    assert deleted(101) == 0
    data = archive_form(client, url, "Client requested closure")
    response = client.post(url, data=data, follow_redirects=True)
    assert response.status_code == 200
    assert "Client requested closure" in response.get_data(as_text=True)
    assert "Aida Owner" in response.get_data(as_text=True)
    assert deleted(101) == 1
    assert count("SELECT COUNT(*) FROM orders WHERE client_id = 101") == 2
    assert "Aru Flowers" not in client.get("/orders/new").get_data(as_text=True)

    assert client.post(url, data=data).status_code == 400
    assert count("SELECT COUNT(*) FROM audit_log WHERE action = 'Archive client #101'") == 1

    restore = client.post("/clients/101/restore").location
    assert client.post(restore, data=archive_form(client, restore)).status_code == 303
    assert deleted(101) == 0
    assert count("SELECT COUNT(*) FROM orders WHERE client_id = 101") == 2
    audit = client.get("/audit?event=archive&kind=client&account_id=101").get_data(as_text=True)
    assert "Archive client #101" in audit and "Client requested closure" in audit
    assert "Restore client #101" not in audit
    audit = client.get("/audit?event=restore&kind=client&account_id=101").get_data(as_text=True)
    assert "Restore client #101" in audit and "Archive client #101" not in audit


def test_deleted_client_login_and_existing_session_are_disabled(client):
    from app import app

    member = app.test_client()
    other_session = app.test_client()
    credentials = {"phone": "+77010000003", "password": "demo1234"}
    for browser in (member, other_session):
        assert browser.post("/login/client", data=credentials).location == "/"
        assert browser.get("/my/orders").status_code == 200

    log_in(client, ADMIN)
    url = "/check/accounts/client/103/archive"
    assert client.post(url, data=archive_form(client, url, "Closure")).status_code == 303
    assert member.get("/my/orders").location == "/login"
    assert member.post("/login/client", data=credentials).location == "/login"

    restore = "/check/accounts/client/103/restore"
    assert client.post(restore, data=archive_form(client, restore)).status_code == 303
    assert other_session.get("/my/orders").location == "/login"
    assert member.post("/login/client", data=credentials).location == "/"
    assert member.get("/my/orders").status_code == 200


def test_only_admin_can_manage_archive(client):
    log_in(client, MANAGER)
    for path in ("/check", "/check/accounts", "/check/accounts/client/104/archive", "/audit"):
        assert client.get(path).status_code == 403
    assert client.post("/clients/104/delete").status_code == 403
    assert client.post("/clients/104/restore").status_code == 403
    assert deleted(104) == 0


def test_archived_employee_cannot_sign_in_until_restored(client):
    from app import app

    browser = app.test_client()
    credentials = {"email": "dana@example.kz", "password": "demo1234"}
    assert browser.post("/login/staff", data=credentials).location == "/"
    log_in(client, ADMIN)
    url = "/check/accounts/employee/2/archive"
    archived = client.post(url, data=archive_form(client, url, "Left the team"))
    assert archived.status_code == 303
    page = client.get(archived.location).get_data(as_text=True)
    assert "Dana Manager" in page and "Left the team" in page
    assert count("SELECT COUNT(*) FROM users WHERE user_id = 2") == 1
    assert count("SELECT COUNT(*) FROM orders WHERE user_id = 2") > 0
    assert browser.get("/orders").location == "/login"
    assert browser.post("/login/staff", data=credentials).location == "/login"

    restore = "/check/accounts/employee/2/restore"
    assert client.post(restore, data=archive_form(client, restore)).status_code == 303
    assert browser.post("/login/staff", data=credentials).location == "/"
    assert browser.get("/orders").status_code == 200


def test_last_active_administrator_remains_available(client):
    log_in(client, ADMIN)
    url = "/check/accounts/employee/1/archive"
    assert client.post(url, data=archive_form(client, url, "Closure")).status_code == 400
    with closing(db.connect()) as conn:
        conn.execute("UPDATE users SET role = 'Admin' WHERE user_id = 2")
    url = "/check/accounts/employee/2/archive"
    assert client.post(url, data=archive_form(client, url, "Left the team")).status_code == 303
    with closing(db.connect()) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="last active Admin"):
            conn.execute("UPDATE users SET role = 'Manager' WHERE user_id = 1")
    assert client.get("/check").status_code == 200


def test_legacy_deleted_client_can_be_restored(client):
    with closing(db.connect()) as conn:
        conn.execute("UPDATE clients SET deleted_at = '2026-11-17 10:00' WHERE client_id = 104")
    log_in(client, ADMIN)
    assert "2026-11-17 10:00" in client.get("/check/accounts?status=archived").get_data(as_text=True)
    restore = "/check/accounts/client/104/restore"
    assert client.post(restore, data=archive_form(client, restore)).status_code == 303
    assert deleted(104) == 0


def test_warehouse_sign_in_checks_employee_archive(client):
    from app import app

    log_in(client, ADMIN)
    url = "/check/accounts/employee/4/archive"
    assert client.post(url, data=archive_form(client, url, "Employee departure")).status_code == 303

    with closing(db.connect()) as conn:
        email = conn.execute("SELECT email FROM users WHERE user_id = 4").fetchone()[0]
    browser = app.test_client()
    credentials = {"email": email, "password": "demo1234"}
    assert browser.post("/warehouse/login", data=credentials).location == "/warehouse/login"
    with browser.session_transaction() as session:
        assert session.get("login") is None

    restore = "/check/accounts/employee/4/restore"
    assert client.post(restore, data=archive_form(client, restore)).status_code == 303
    assert browser.post("/warehouse/login", data=credentials).location == "/warehouse/"
    assert browser.get("/warehouse/").status_code == 200


@sqlite_only                     # checks SQLite text of the rules (GLOB, trigger syntax)
def test_if_audit_write_fails_the_account_change_is_rolled_back(client):
    log_in(client, ADMIN)
    with closing(db.connect()) as conn:
        conn.execute("""CREATE TRIGGER test_reject_archive_audit BEFORE INSERT ON audit_log
            WHEN NEW.action = 'Archive client #101'
            BEGIN SELECT RAISE(ABORT, 'audit unavailable'); END""")
    url = "/check/accounts/client/101/archive"
    data = archive_form(client, url, "Duplicate")
    with pytest.raises(sqlite3.IntegrityError, match="audit unavailable"):
        client.post(url, data=data)
    assert deleted(101) == 0
    assert count("SELECT COUNT(*) FROM account_archive WHERE account_id = 101") == 0       # ROLLBACK: no archive row
    assert count("SELECT COUNT(*) FROM audit_log WHERE action = 'Archive client #101'") == 0

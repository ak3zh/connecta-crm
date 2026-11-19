"""Checks for Database check (Almas): structure, rules, bad data is always rejected, soft delete."""
import db
from conftest import count

ADMIN = {"kind": "user", "id": 1, "name": "Aida Owner", "role": "Admin"}
MANAGER = {"kind": "user", "id": 2, "name": "Dana Manager", "role": "Manager"}


def log_in(client, who):
    with client.session_transaction() as s:
        s["login"] = who


def deleted(client_id):
    return count("SELECT deleted_at IS NOT NULL FROM clients WHERE client_id = ?", client_id)


def test_structure_and_health(client):
    page = client.get("/check").get_data(as_text=True)
    for pk in ["user_id", "client_id", "product_id", "order_id", "order_item_id", "task_id", "history_id"]:
        assert f"<code>{pk}</code>" in page, pk                      # every table has its primary key
    assert "order_id → orders.order_id" in page                    # a foreign key is shown
    assert "no orphan rows" in page and ">ok<" in page


def test_column_rules_are_shown(client):
    page = client.get("/check").get_data(as_text=True)
    assert "phone GLOB" in page and "email LIKE" in page and "price &gt; 0" in page   # CHECK rules
    assert "NULL allowed" in page and "UNIQUE" in page and "RESTRICT" in page


def test_all_bad_data_is_rejected(client):
    before = [count(f"SELECT COUNT(*) FROM {t}") for t in ["users", "clients", "products", "orders", "tasks"]]
    page = client.post("/check").get_data(as_text=True)
    assert page.count("Rejected ✓") == 12 and "NOT rejected" not in page and "12 of 12 rejected" in page
    for text in ["CHECK constraint failed: phone", "CHECK constraint failed: email", "CHECK constraint failed: price",
                 "UNIQUE constraint failed: clients.phone", "UNIQUE constraint failed: users.email",
                 "UNIQUE constraint failed: orders.order_id", "FOREIGN KEY constraint failed", "client is deleted"]:
        assert text in page, text
    # ROLLBACK: nothing was added or deleted, client 104 is still active
    after = [count(f"SELECT COUNT(*) FROM {t}") for t in ["users", "clients", "products", "orders", "tasks"]]
    assert before == after and deleted(104) == 0


def test_soft_delete_keeps_history_and_restore(client):
    log_in(client, ADMIN)
    page = client.post("/clients/101/delete", follow_redirects=True).get_data(as_text=True)
    assert "Client 101 deleted (soft delete" in page and deleted(101) == 1
    # the row and the history are still there
    assert count("SELECT COUNT(*) FROM clients WHERE client_id = 101") == 1
    assert count("SELECT COUNT(*) FROM orders WHERE client_id = 101") == 2
    # a deleted client is not offered for a new order, and the database rejects a new order for him
    assert "Aru Flowers" not in client.get("/orders/new").get_data(as_text=True)
    data = {"client_id": "101", "user_id": "2", "order_date": "2026-11-17", "delivery_date": "2026-11-18",
            "product_id": "4", "quantity": "1"}
    page = client.post("/orders/new", data=data).get_data(as_text=True)
    assert "Soft delete rule" in page and count("SELECT COUNT(*) FROM orders") == 4
    # restore -> active again, a new order is possible
    page = client.post("/clients/101/restore", follow_redirects=True).get_data(as_text=True)
    assert "Client 101 restored" in page and deleted(101) == 0
    assert client.post("/orders/new", data=data).status_code == 302 and count("SELECT COUNT(*) FROM orders") == 5


def test_deleted_client_cannot_log_in(client):
    log_in(client, ADMIN)
    client.post("/clients/103/delete")
    client.post("/logout")
    page = client.post("/login/client", data={"phone": "+77010000003", "password": "demo1234"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Logged in as client" not in page


def test_only_admin_can_delete_or_restore(client):
    log_in(client, MANAGER)
    page = client.post("/clients/104/delete", follow_redirects=True).get_data(as_text=True)
    assert "Only the Admin" in page and deleted(104) == 0
    conn = db.connect()
    conn.execute("UPDATE clients SET deleted_at = '2026-11-17 10:00' WHERE client_id = 104")
    conn.close()
    page = client.post("/clients/104/restore", follow_redirects=True).get_data(as_text=True)
    assert "Only the Admin" in page and deleted(104) == 1

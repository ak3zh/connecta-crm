"""Checks for Database check (Almas): structure, no orphans, a missing id is never saved."""
import db
from conftest import count


def test_structure_and_health(client):
    page = client.get("/check").get_data(as_text=True)
    for pk in ["user_id", "client_id", "product_id", "order_id", "order_item_id", "task_id"]:
        assert f"<code>{pk}</code>" in page, pk                      # every table has its primary key
    assert "order_id → orders.order_id" in page                    # a foreign key is shown
    assert "no orphan rows" in page and ">ok<" in page


def test_rows_with_missing_ids_are_rejected(client):
    page = client.post("/check").get_data(as_text=True)
    assert page.count("Rejected ✓") == 4 and "NOT rejected" not in page
    assert "FOREIGN KEY constraint failed" in page
    # ROLLBACK: nothing was added
    assert count("SELECT COUNT(*) FROM order_items") == 5 and count("SELECT COUNT(*) FROM tasks") == 3
    assert count("SELECT COUNT(*) FROM clients") == 4


def test_column_rules_are_shown(client):
    page = client.get("/check").get_data(as_text=True)
    assert "phone GLOB" in page and "email LIKE" in page and "price &gt; 0" in page   # CHECK rules
    assert "NULL allowed" in page and "UNIQUE" in page and "RESTRICT" in page


def test_client_with_orders_cannot_be_deleted(client):
    page = client.post("/clients/101/delete", follow_redirects=True).get_data(as_text=True)
    assert "ON DELETE RESTRICT" in page and "Nothing was deleted" in page
    assert count("SELECT COUNT(*) FROM clients WHERE client_id = 101") == 1


def test_client_without_orders_can_be_deleted_only_by_admin(client):
    conn = db.connect()                                              # a new client with no orders and no tasks
    conn.execute("INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
                 "VALUES (105, 'Blue Bakery', '+77010000005', 3, '2026-11-12')")
    conn.close()
    assert count("SELECT COUNT(*) FROM clients WHERE client_id = 105") == 1
    with client.session_transaction() as s:
        s["login"] = {"kind": "user", "id": 2, "name": "Dana Manager", "role": "Manager"}
    page = client.post("/clients/105/delete", follow_redirects=True).get_data(as_text=True)
    assert "Only the Admin" in page and count("SELECT COUNT(*) FROM clients WHERE client_id = 105") == 1
    with client.session_transaction() as s:
        s["login"] = {"kind": "user", "id": 1, "name": "Aida Owner", "role": "Admin"}
    page = client.post("/clients/105/delete", follow_redirects=True).get_data(as_text=True)
    assert "Client 105 deleted" in page and count("SELECT COUNT(*) FROM clients WHERE client_id = 105") == 0

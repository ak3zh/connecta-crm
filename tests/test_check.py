"""Checks for Database check (Almas): structure, no orphans, a missing id is never saved."""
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

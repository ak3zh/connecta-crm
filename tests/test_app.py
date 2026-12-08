"""Checks for Connecta CRM. Run: .venv/bin/python -m pytest -q

Every test uses its own temporary copy of the database, so connecta.db is never touched.
"""
import os
import sqlite3
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import app as crm  # noqa: E402
import db  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "connecta.db"))
    db.reset_db()                      # fresh copy built from connecta_crm.sql
    crm.app.config["TESTING"] = True
    return crm.app.test_client()


def count(sql, *params):
    conn = db.connect()
    value = conn.execute(sql, params).fetchone()[0]
    conn.close()
    return value


def stock(product_id):
    return count("SELECT stock_quantity FROM products WHERE product_id = ?", product_id)


ORDER_FORM = {"client_id": "104", "user_id": "3", "order_date": "2026-10-29", "delivery_date": "2026-10-31"}


def test_every_page_returns_200(client):
    for url in ["/", "/orders/new", "/orders", "/orders/5001", "/database", "/static/erd.png", "/static/style.css"]:
        assert client.get(url).status_code == 200, url
    for url in ["/tables", "/sql", "/tests", "/next"]:             # these pages were removed
        assert client.get(url).status_code == 404, url
    assert client.get("/orders/9999").status_code == 404


def test_valid_order_is_saved(client):
    orders, items = count("SELECT COUNT(*) FROM orders"), count("SELECT COUNT(*) FROM order_items")
    stock4 = stock(4)

    data = dict(ORDER_FORM, product_id="4", quantity="2")            # one product line
    response = client.post("/orders/new", data=data)

    assert response.status_code == 302 and response.location.endswith("/orders/5005")
    assert count("SELECT COUNT(*) FROM orders") == orders + 1
    assert count("SELECT COUNT(*) FROM order_items") == items + 1
    assert stock(4) == stock4 - 2
    # total = 2 × 9500, unit_price = current product price
    assert count("SELECT total_amount FROM orders WHERE order_id = 5005") == 19000
    assert count("SELECT unit_price FROM order_items WHERE order_id = 5005 AND product_id = 4") == 9500
    assert count("SELECT status = 'New' FROM orders WHERE order_id = 5005") == 1
    page = client.get("/orders/5005").get_data(as_text=True)
    assert "Green Market" in page and "Order 5005 saved" in page


def test_order_with_too_much_quantity_is_rolled_back(client):
    orders, items = count("SELECT COUNT(*) FROM orders"), count("SELECT COUNT(*) FROM order_items")

    data = dict(ORDER_FORM, product_id="2", quantity="10")           # Gift box: stock is 8
    page = client.post("/orders/new", data=data).get_data(as_text=True)

    assert "Nothing was saved (ROLLBACK)" in page and "not enough products in stock" in page
    assert count("SELECT COUNT(*) FROM orders") == orders            # step 1 was undone
    assert count("SELECT COUNT(*) FROM order_items") == items        # step 2 was undone
    assert stock(2) == 8


def test_order_with_bad_dates_is_rejected(client):
    data = dict(ORDER_FORM, delivery_date="2026-10-01", product_id=["4"], quantity=["1"])
    page = client.post("/orders/new", data=data).get_data(as_text=True)
    assert "delivery date cannot be earlier" in page and "ROLLBACK" in page
    assert count("SELECT COUNT(*) FROM orders") == 4 and stock(4) == 25


@pytest.mark.parametrize("field, column", [("client_id", "orders.client_id"), ("user_id", "orders.user_id"),
                                           ("delivery_date", "orders.delivery_date")])
def test_empty_order_field_names_the_column(client, field, column):
    data = dict(ORDER_FORM, product_id=["4"], quantity=["1"], **{field: ""})
    page = client.post("/orders/new", data=data).get_data(as_text=True)
    assert f"NOT NULL rule: {column} is required" in page and "ROLLBACK" in page
    assert count("SELECT COUNT(*) FROM orders") == 4


def test_bad_quantity_saves_nothing(client):
    for qty in ["", "2.5", "abc", "0", "-1"]:
        page = client.post("/orders/new", data=dict(ORDER_FORM, product_id=["4"], quantity=[qty])).get_data(as_text=True)
        assert "Nothing was saved" in page, qty
    assert count("SELECT COUNT(*) FROM orders") == 4 and stock(4) == 25


def test_database_rejects_bad_rows(client):
    # The rules live in the database: CHECK, UNIQUE, FOREIGN KEY and TRIGGERS reject bad rows by themselves
    conn = db.connect()
    try:
        for sql, message in (
                ("INSERT INTO orders VALUES (5001, 101, 2, '2026-10-29', '2026-10-30', 'New', 12500)", "UNIQUE|duplicate"),
                ("INSERT INTO orders VALUES (5005, 777, 2, '2026-10-29', '2026-10-30', 'New', 12500)", "FOREIGN KEY|foreign key"),
                ("INSERT INTO orders VALUES (5005, 101, 2, '2026-10-29', '2026-10-20', 'New', 12500)", "delivery_date|check"),
                ("INSERT INTO payments (payment_id, order_id, amount, paid_at, method) "
                 "VALUES (99, 5001, 1000, '2026-12-01', 'Cash')", "more than the order still owes"),
                ("UPDATE products SET supplier_id = 4 WHERE product_id = 1", "another business")):
            with pytest.raises(sqlite3.IntegrityError, match=message):
                conn.execute(sql)
    finally:
        conn.close()
    assert count("SELECT COUNT(*) FROM orders") == 4 and count("SELECT COUNT(*) FROM payments WHERE order_id = 5001") == 1


def status(order_id):
    conn = db.connect()
    value = conn.execute("SELECT status FROM orders WHERE order_id = ?", (order_id,)).fetchone()[0]
    conn.close()
    return value


def test_order_status_buttons(client):
    page = client.get("/orders/5003").get_data(as_text=True)           # 5003 is New in the sample data
    assert 'value="Paid"' in page and 'value="Cancelled"' in page and 'value="Delivered"' in page   # Delivered = on credit

    page = client.post("/orders/5003/status", data={"status": "Paid"}, follow_redirects=True).get_data(as_text=True)
    assert status(5003) == "Paid" and "status changed from New to Paid" in page
    client.post("/orders/5003/status", data={"status": "Delivered"})
    assert status(5003) == "Delivered"
    page = client.get("/orders/5003").get_data(as_text=True)
    assert "final status" in page and 'name="status"' not in page        # no buttons any more


def test_wrong_status_change_is_refused(client):
    # wrong step: a Paid order cannot go back to New (New -> Delivered is allowed: delivered on credit)
    page = client.post("/orders/5002/status", data={"status": "New"}, follow_redirects=True).get_data(as_text=True)
    assert "Not allowed" in page and status(5002) == "Paid"
    # unknown status: the CHECK rule in the database rejects it
    page = client.post("/orders/5003/status", data={"status": "Lost"}, follow_redirects=True).get_data(as_text=True)
    assert "status can only be one of the allowed values" in page and status(5003) == "New"
    # order that does not exist
    assert client.post("/orders/9999/status", data={"status": "Paid"}).status_code == 404


def test_reset_rebuilds_the_data(client):
    client.post("/orders/new", data=dict(ORDER_FORM, product_id=["4"], quantity=["1"]))
    assert count("SELECT COUNT(*) FROM orders") == 5
    client.post("/reset")
    assert count("SELECT COUNT(*) FROM orders") == 4 and stock(4) == 25


def test_one_order_with_several_lines(client):
    data = dict(ORDER_FORM, product_id=["4", "1", "2"], quantity=["2", "1", "3"])   # 3 lines
    response = client.post("/orders/new", data=data)
    assert response.location.endswith("/orders/5005")
    assert count("SELECT COUNT(*) FROM order_items WHERE order_id = 5005") == 3
    assert count("SELECT total_amount FROM orders WHERE order_id = 5005") == 2 * 9500 + 12500 + 3 * 3000
    assert (stock(4), stock(1), stock(2)) == (23, 39, 5)
    page = client.get("/orders/new").get_data(as_text=True)
    assert "+ Add line" in page and 'data-price="9500"' in page


def test_bad_second_line_undoes_the_first(client):
    # line 1 is fine, line 2 wants 10 × Gift box (stock 8) -> ROLLBACK of everything
    data = dict(ORDER_FORM, product_id=["4", "2"], quantity=["1", "10"])
    page = client.post("/orders/new", data=data).get_data(as_text=True)
    assert "Nothing was saved (ROLLBACK)" in page
    assert count("SELECT COUNT(*) FROM orders") == 4 and stock(4) == 25 and stock(2) == 8
    assert count("SELECT COUNT(*) FROM order_status_history") == 7


def test_status_history(client):
    client.post("/orders/new", data=dict(ORDER_FORM, product_id="4", quantity="1"))         # order 5005
    assert count("SELECT COUNT(*) FROM order_status_history WHERE order_id = 5005 "
                 "AND old_status IS NULL AND new_status = 'New' AND changed_by IS NULL") == 1
    with client.session_transaction() as s:                                              # Timur is logged in
        s["login"] = {"kind": "user", "id": 3, "name": "Timur Manager", "role": "Manager"}
    client.post("/orders/5003/status", data={"status": "Paid"})
    assert count("SELECT COUNT(*) FROM order_status_history WHERE order_id = 5003 "
                 "AND old_status = 'New' AND new_status = 'Paid' AND changed_by = 3") == 1
    page = client.get("/orders/5003").get_data(as_text=True)
    assert "Status history" in page and "Timur Manager" in page and "order created" in page
    # a refused change writes no history
    client.post("/orders/5003/status", data={"status": "Lost"})
    assert count("SELECT COUNT(*) FROM order_status_history WHERE order_id = 5003") == 2


def test_sample_history_matches_the_orders(client):
    # the last history row of every order = its current status
    assert count("""SELECT COUNT(*) FROM orders o WHERE o.status <> (SELECT h.new_status FROM order_status_history h
                    WHERE h.order_id = o.order_id ORDER BY h.history_id DESC LIMIT 1)""") == 0


def test_cancel_returns_products_to_stock(client):
    # order 5003 (New) has 2 × Coffee beans; stock of Coffee beans is 25
    page = client.post("/orders/5003/status", data={"status": "Cancelled"}, follow_redirects=True).get_data(as_text=True)
    assert status(5003) == "Cancelled" and stock(4) == 27 and "products returned to stock" in page
    assert count("SELECT COUNT(*) FROM order_status_history WHERE order_id = 5003 AND new_status = 'Cancelled'") == 1


def test_home_tasks_can_be_collapsed(client, monkeypatch):
    monkeypatch.setitem(crm.app.config, "DEMO_MODE", True)        # no login needed
    page = client.get("/").get_data(as_text=True)
    assert 'aria-controls="tasks-list"' in page and 'id="tasks-list"' in page and "Collapse" in page
    page = client.get("/?lang=ru").get_data(as_text=True)
    assert 'data-closed="Развернуть"' in page and "Свернуть" in page


def test_orders_page_has_summary_tabs_and_search(client, monkeypatch):
    monkeypatch.setitem(crm.app.config, "DEMO_MODE", True)        # no login needed
    page = client.get("/orders?lang=ru").get_data(as_text=True)
    assert "Сумма заказов" in page and "Долги клиентов" in page and 'id="table-search"' in page
    assert "#5004" in page and "#5001" in page and "позиций: 2" in page and "built-in" not in page and 'data-href="/orders/5001"' in page
    page = client.get("/orders?status=Cancelled").get_data(as_text=True)
    assert "#5001" not in page and "Нет заказов с этим статусом" in page   # the sample data has no cancelled order
    assert client.get("/orders?status=Bad").status_code == 200            # an unknown status shows every order

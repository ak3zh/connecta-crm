"""Checks for Connecta CRM. Run: .venv/bin/python -m pytest -q

Every test uses its own temporary copy of the database, so connecta.db is never touched.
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
    for url in ["/", "/orders/new", "/orders", "/orders/5001", "/tables", "/database",
                "/sql", "/tests", "/next", "/static/erd.png", "/static/style.css"]:
        assert client.get(url).status_code == 200, url
    assert client.post("/tests", data={"test": "all"}).status_code == 200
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


def test_rule_tests_page_shows_real_ids(client):
    page = client.get("/tests").get_data(as_text=True)
    assert "{order_id}" not in page and "{client_id}" not in page and "(5005, 777," in page


def test_built_rule_tests_are_rejected(client):
    built = [test for test in crm.RULE_TESTS if test.get("ready", True)]
    assert [test["key"] for test in built] == ["pk", "fk", "dates"]      # tests 4-6 are not built yet
    for test in built:
        result = crm.run_rule_test(test)
        assert result["rejected"], test["key"]
        assert result["error"].startswith("sqlite3.IntegrityError")
    assert count("SELECT COUNT(*) FROM orders") == 4                     # ROLLBACK: nothing changed
    page = client.post("/tests", data={"test": "all"}).get_data(as_text=True)
    assert page.count("Rejected ✓") == 3 and "3 of 3 rejected" in page and "3 tests not built yet" in page
    # a test that is not built yet does not run
    page = client.post("/tests", data={"test": "stock"}).get_data(as_text=True)
    assert "Rejected ✓" not in page


def test_sql_vip_query_returns_only_order_5002(client):
    result = crm.run_select(crm.VIP_SQL)
    assert result["error"] is None
    assert [tuple(row) for row in result["rows"]] == [(5002, 102, 126000)]
    page = client.get("/sql").get_data(as_text=True)
    assert "126000" in page and "Nurlan Auto" in page and "Business decision" in page


def test_reset_rebuilds_the_data(client):
    client.post("/orders/new", data=dict(ORDER_FORM, product_id=["4"], quantity=["1"]))
    assert count("SELECT COUNT(*) FROM orders") == 5
    client.post("/reset")
    assert count("SELECT COUNT(*) FROM orders") == 4 and stock(4) == 25

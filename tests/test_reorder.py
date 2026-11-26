"""Checks for Order history and Repeat order (Aslanbek).
Sample: Aru Flowers (client 101) has order 5001 (Roses x2 + Gift box x1) and order 5004 (Roses x3, the newest)."""
import re
from datetime import date, timedelta

import pytest

import db
from conftest import count


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as s:
        s["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


def page(client, url):
    return client.get(url, follow_redirects=True).get_data(as_text=True)


def run(sql, *params):
    conn = db.connect()
    conn.execute(sql, params)
    conn.close()


def order_ids(html):
    return sorted(int(n) for n in re.findall(r'href="/orders/(\d+)/repeat"', html))


def test_history_shows_every_order_with_its_products(client):
    html = page(client, "/orders/history")
    assert order_ids(html) == [5001, 5002, 5003, 5004]
    assert "Roses (pack of 25) ×2, Gift box ×1" in html
    html = page(client, "/orders/history?client_id=101")
    assert order_ids(html) == [5001, 5004] and "The newest order of this client is <strong>#5004</strong>" in html


def test_client_sees_only_his_orders_and_repeats_the_last(client, monkeypatch):
    from app import app as crm_app
    monkeypatch.setitem(crm_app.config, "DEMO_MODE", False)          # the real site: the client is logged in
    log_in(client, "client", 101, "Aru Flowers", "Client")
    html = page(client, "/orders/history")
    assert order_ids(html) == [5001, 5004] and "Sunny Cafe" not in html
    assert client.get("/orders/repeat-last").location.endswith("/orders/5004/repeat")


def test_check_page_shows_prices_now(client):
    run("UPDATE products SET price = 13000 WHERE product_id = 1")       # roses are more expensive now
    html = page(client, "/orders/5004/repeat")
    assert "Roses (pack of 25)" in html and "13,000 ₸" in html and "↑ more" in html
    assert "39,000 ₸" in html and "(was 37,500 ₸)" in html             # 3 x 13,000 instead of 3 x 12,500
    assert count("SELECT COUNT(*) FROM orders") == 4                    # nothing saved yet


def test_repeat_saves_a_new_order_in_one_transaction(client):
    log_in(client, "user", 2, "Dana Manager", "Manager")
    answer = client.post("/orders/5001/repeat")
    assert answer.status_code == 302 and answer.location.endswith("/orders/5005")
    new = db.connect().execute("SELECT * FROM orders WHERE order_id = 5005").fetchone()
    assert (new["client_id"], new["user_id"], new["status"], new["total_amount"]) == (101, 2, "New", 28000)
    assert new["order_date"] == date.today().isoformat()
    assert new["delivery_date"] == (date.today() + timedelta(days=2)).isoformat()   # the same 2 days as before
    assert count("SELECT COUNT(*) FROM order_items WHERE order_id = 5005") == 2
    assert count("SELECT stock_quantity FROM products WHERE product_id = 1") == 38    # 40 - 2 roses
    assert count("SELECT stock_quantity FROM products WHERE product_id = 2") == 7     # 8 - 1 gift box
    assert count("SELECT changed_by FROM order_status_history WHERE order_id = 5005 AND new_status = 'New'") == 2


def test_not_enough_stock_saves_nothing(client):
    run("UPDATE products SET stock_quantity = 0 WHERE product_id = 2")  # no gift boxes left
    assert "Not enough in stock now: Gift box" in page(client, "/orders/5001/repeat")
    html = client.post("/orders/5001/repeat", follow_redirects=True).get_data(as_text=True)
    assert "was NOT repeated" in html and "not enough products in stock" in html
    assert count("SELECT COUNT(*) FROM orders") == 4
    assert count("SELECT stock_quantity FROM products WHERE product_id = 1") == 40    # ROLLBACK: roses untouched


def test_a_client_cannot_repeat_another_clients_order(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    assert client.get("/orders/5002/repeat").status_code == 403       # order of Nurlan Auto
    assert client.post("/orders/5002/repeat").status_code == 403
    assert client.get("/orders/9999/repeat").status_code == 404
    assert count("SELECT COUNT(*) FROM orders") == 4


def test_archived_client_is_rejected_by_the_database(client):
    run("UPDATE clients SET deleted_at = '2026-11-27 10:00' WHERE client_id = 101")
    assert "This client is archived" in page(client, "/orders/5004/repeat")
    html = client.post("/orders/5004/repeat", follow_redirects=True).get_data(as_text=True)
    assert "was NOT repeated" in html and "archived" in html and count("SELECT COUNT(*) FROM orders") == 4


def test_client_repeat_is_written_as_done_by_the_client(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    client.post("/orders/5004/repeat")
    assert count("SELECT COUNT(*) FROM orders WHERE order_id = 5005 AND client_id = 101") == 1
    assert count("SELECT changed_by FROM order_status_history WHERE order_id = 5005") is None   # not a staff member


def test_staff_must_choose_a_client_for_repeat_last(client):
    assert "Choose a client first" in page(client, "/orders/repeat-last")
    run("INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at) "
        "VALUES (105, 'New Shop', '+77010000005', 2, '2026-11-27')")
    assert "has no orders yet" in page(client, "/orders/repeat-last?client_id=105")


def test_warehouse_cannot_open_the_history(client):
    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    assert client.get("/orders/history").status_code == 403


def test_order_page_has_the_repeat_button(client):
    assert 'href="/orders/5001/repeat"' in page(client, "/orders/5001")

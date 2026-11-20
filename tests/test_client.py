"""Checks for the client account (Dias): totals, VIP, ask for a call, cancel a New order."""
from conftest import count


def log_in(client, client_id, name):
    with client.session_transaction() as s:
        s["login"] = {"kind": "client", "id": client_id, "name": name, "role": "Client"}


def test_account_needs_a_client(client):
    assert client.get("/me").status_code == 302                      # not logged in
    log_in(client, 101, "Aru Flowers")
    assert client.get("/").location.endswith(("/me", "/my/orders"))  # a client starts on his own page


def test_account_shows_totals_manager_and_orders(client):
    log_in(client, 101, "Aru Flowers")                               # orders 5001 (28,000) and 5004 (37,500)
    page = client.get("/me").get_data(as_text=True)
    assert "Hello, Aru Flowers" in page and "65,500 ₸" in page and "Dana Manager" in page
    assert "Order 5001" in page and "Order 5004" in page and "Order 5002" not in page   # only his orders
    assert "34,500 ₸" in page and "left" in page                     # 100,000 - 65,500 to VIP
    log_in(client, 102, "Nurlan Auto")                               # order 5002: 126,000
    assert "VIP ★" in client.get("/me").get_data(as_text=True)


def test_ask_for_a_call_creates_one_task(client):
    log_in(client, 103, "Sunny Cafe")
    page = client.post("/me/call", data={"note": "new menu"}, follow_redirects=True).get_data(as_text=True)
    assert "Request sent" in page
    assert count("SELECT COUNT(*) FROM tasks WHERE client_id = 103 AND user_id = 3 AND status = 'Open' "
                 "AND title = 'Client asked for a call: new menu'") == 1
    page = client.post("/me/call", follow_redirects=True).get_data(as_text=True)    # second time
    assert "already asked" in page and count("SELECT COUNT(*) FROM tasks WHERE client_id = 103") == 2


def test_client_cancels_only_his_new_order(client):
    log_in(client, 101, "Aru Flowers")
    stock_before = count("SELECT stock_quantity FROM products WHERE product_id = 1")
    page = client.post("/me/orders/5004/cancel", follow_redirects=True).get_data(as_text=True)   # 5004: New, 3 roses
    assert "Order 5004 cancelled" in page
    assert count("SELECT status = 'Cancelled' FROM orders WHERE order_id = 5004") == 1
    assert count("SELECT stock_quantity FROM products WHERE product_id = 1") == stock_before + 3
    # 5001 is Delivered, 5003 belongs to Sunny Cafe: both refused
    assert "only a New order" in client.post("/me/orders/5001/cancel", follow_redirects=True).get_data(as_text=True)
    assert "not your order" in client.post("/me/orders/5003/cancel", follow_redirects=True).get_data(as_text=True)
    assert count("SELECT COUNT(*) FROM orders WHERE order_id = 5003 AND status = 'New'") == 1


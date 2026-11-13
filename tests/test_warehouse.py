"""Checks for the Warehouse (Danil): register with a hashed password, create product, receive stock."""
from conftest import count

NEW = {"full_name": "New Employee", "email": "new@example.kz", "password": "secret123"}


def log_in(client, email="store@example.kz", password="demo1234"):
    return client.post("/warehouse/login", data={"email": email, "password": password}, follow_redirects=True)


def stock(product_id):
    return count("SELECT stock_quantity FROM products WHERE product_id = ?", product_id)


def test_page_needs_login(client):
    assert client.get("/warehouse/").location.endswith("/warehouse/login")
    client.post("/warehouse/receive", data={"product_id": "2", "arrived": "10"})
    assert stock(2) == 8                                                   # nothing changed


def test_register_saves_only_a_hash(client):
    page = client.post("/warehouse/register", data=NEW, follow_redirects=True).get_data(as_text=True)
    assert "Account created" in page
    assert count("SELECT COUNT(*) FROM users WHERE email = 'new@example.kz' AND role = 'Warehouse' "
                 "AND password_hash LIKE 'scrypt:%'") == 1
    assert count("SELECT COUNT(*) FROM users WHERE password_hash LIKE '%secret123%'") == 0
    assert "Existing products" in log_in(client, "new@example.kz", "secret123").get_data(as_text=True)


def test_bad_registration_is_rejected(client):
    for data, text in [(dict(NEW, email="store@example.kz"), "UNIQUE rule"),
                       (dict(NEW, email="not-an-email"), "CHECK rule"),
                       (dict(NEW, password="short"), "at least 8")]:
        assert text in client.post("/warehouse/register", data=data).get_data(as_text=True), text
    assert count("SELECT COUNT(*) FROM users") == 4
    assert "Wrong email or password" in log_in(client, "dana@example.kz").get_data(as_text=True)   # a manager


def test_create_product_and_price_zero(client):
    log_in(client)
    page = client.post("/warehouse/products", data={"product_name": "Tea", "price": "0", "stock_quantity": "5"},
                       follow_redirects=True).get_data(as_text=True)
    assert "price must be greater than 0" in page and count("SELECT COUNT(*) FROM products") == 4
    client.post("/warehouse/products", data={"product_name": "Tea", "price": "2500", "stock_quantity": "5"})
    assert count("SELECT COUNT(*) FROM products WHERE product_name = 'Tea' AND price = 2500") == 1


def test_receive_adds_to_old_stock(client):
    page = log_in(client).get_data(as_text=True)
    assert 'data-stock="8"' in page                                        # Gift box: price and stock for the JS
    client.post("/warehouse/receive", data={"product_id": "2", "arrived": "10"})
    assert stock(2) == 18                                                  # 8 + 10, not 10
    for bad in ["0", "-3", "abc"]:
        client.post("/warehouse/receive", data={"product_id": "2", "arrived": bad})
    assert stock(2) == 18

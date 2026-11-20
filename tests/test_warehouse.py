"""Checks for the Warehouse (Danil): register with a hashed password, create product, receive stock,
search / filter the products, find a product by its barcode."""
import sqlite3

import pytest

import db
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


GIFT_BOX = "4870123000029"                                                 # sample barcode of product 2


def page(client, url):
    return client.get(url, follow_redirects=True).get_data(as_text=True)


def test_receive_adds_to_old_stock(client):
    log_in(client)
    found = page(client, "/warehouse/?barcode=" + GIFT_BOX)
    assert 'data-stock="8"' in found                                       # Gift box: stock for the JS preview
    done = client.post("/warehouse/receive", data={"barcode": GIFT_BOX, "arrived": "10"},
                       follow_redirects=True).get_data(as_text=True)
    assert stock(2) == 18 and "Gift box 8 + 10 = 18" in done               # 8 + 10, not 10
    for bad in ["0", "-3", "abc"]:
        client.post("/warehouse/receive", data={"barcode": GIFT_BOX, "arrived": bad})
    client.post("/warehouse/receive", data={"barcode": "9999999999994", "arrived": "5"})   # unknown barcode
    assert stock(2) == 18


def test_scan_finds_the_product(client):
    log_in(client)
    found = page(client, "/warehouse/?barcode=487 0123 000029")            # spaces typed by a person are ignored
    assert "Gift box" in found and "3,000 ₸" in found and 'id="after"' in found
    assert 'aria-label="Barcode 4870123000029"' in found                   # the bars are drawn
    assert 'class="picked"' in found                                       # its row is marked in the list


@pytest.mark.parametrize("code, reason", [("12345", "has 13 digits, this one has 5"),
                                          ("48701230000ab", "only digits"),
                                          ("4870123000028", "check) digit does not match"),
                                          ("4870123000098", "No product has this barcode yet")])
def test_scan_explains_why_nothing_was_found(client, code, reason):
    log_in(client)
    result = page(client, "/warehouse/?barcode=" + code)
    assert reason in result and 'id="after"' not in result


def test_unknown_barcode_is_filled_into_the_new_product_form(client):
    log_in(client)
    assert 'name="barcode" value="4870123000098"' in page(client, "/warehouse/?barcode=4870123000098")


def test_search_filter_and_sort(client):
    log_in(client)
    found = page(client, "/warehouse/?q=gift")
    assert "Showing 1 of 4 products" in found and "Gift box" in found and "Car oil" not in found
    assert "Showing 1 of 4" in page(client, "/warehouse/?q=000036")         # part of a barcode: Car oil 5L
    assert "Gift box" in page(client, "/warehouse/?stock=low")              # 8 < 10
    assert "No products found" in page(client, "/warehouse/?stock=out")
    by_stock = page(client, "/warehouse/?sort=stock")
    assert by_stock.index("Gift box") < by_stock.index("Car oil") < by_stock.index("Roses")
    hacked = page(client, "/warehouse/?sort=price;DROP TABLE products&stock=x")   # unknown values are ignored
    assert "Showing 4 of 4" in hacked and count("SELECT COUNT(*) FROM products") == 4


def test_receive_keeps_the_filter(client):
    log_in(client)
    answer = client.post("/warehouse/receive", data={"barcode": GIFT_BOX, "arrived": "1", "stock": "low", "q": "gift"})
    assert answer.location.endswith("/warehouse/?q=gift&stock=low")


def test_new_product_gets_a_barcode(client):
    log_in(client)
    client.post("/warehouse/products", data={"product_name": "Tea", "price": "2500", "stock_quantity": "5"})
    assert count("SELECT barcode FROM products WHERE product_name = 'Tea'") == "2000000000053"   # 200 + id 5 + check
    client.post("/warehouse/products", data={"product_name": "Cake", "price": "4000", "stock_quantity": "2",
                                             "barcode": "4870123000098"})
    assert count("SELECT product_name FROM products WHERE barcode = '4870123000098'") == "Cake"


@pytest.mark.parametrize("barcode, text", [(GIFT_BOX, "UNIQUE rule: this barcode already belongs"),
                                           ("123456789012", "exactly 13 digits"),
                                           ("12345678901ab", "exactly 13 digits"),
                                           ("4870123000028", "check) digit does not match")])
def test_bad_barcode_is_rejected(client, barcode, text):
    log_in(client)
    answer = client.post("/warehouse/products", data={"product_name": "Copy", "price": "100", "stock_quantity": "1",
                                                      "barcode": barcode}, follow_redirects=True)
    assert text in answer.get_data(as_text=True) and count("SELECT COUNT(*) FROM products") == 4


def test_database_itself_demands_a_barcode(client):
    conn = db.connect()
    assert all(db.ean13_ok(row[0]) for row in conn.execute("SELECT barcode FROM products"))
    with pytest.raises(sqlite3.IntegrityError, match="NOT NULL"):
        conn.execute("INSERT INTO products (product_id, product_name, price, stock_quantity) VALUES (9, 'X', 1, 1)")
    conn.close()

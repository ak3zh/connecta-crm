"""Search everywhere (/search, features/search.py): clients, orders, tasks and products in one place."""
import app as crm


def log_in(client, login):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/staff", data={"email": login, "password": "demo1234"})


def text(response):
    return response.get_data(as_text=True)


def test_one_search_finds_four_kinds_of_data(client):
    log_in(client, "owner@example.kz")
    page = text(client.get("/search?q=Aru"))
    assert 'id="clients"' in page and 'id="orders"' in page and 'id="tasks"' in page and 'id="products"' in page
    assert "<mark>Aru</mark> Flowers" in page                        # the found piece is highlighted
    assert "/clients/101" in page and "/orders/5001" in page          # a client, his order and his task
    assert "Call <mark>Aru</mark> Flowers about the next order" in page
    page = text(client.get("/search?q=coffee"))
    assert "<mark>Coffee</mark> beans 1kg" in page                    # a product (the case does not matter)


def test_order_number_phone_and_barcode(client):
    log_in(client, "owner@example.kz")
    assert "/orders/5004" in text(client.get("/search?q=%235004"))    # "#5004"
    page = text(client.get("/search?q=701 000 00 02"))               # a phone with spaces
    assert "Nurlan Auto" in page
    assert "Nothing found." in text(client.get("/search?q=zzzz"))


def test_search_stays_in_the_chosen_business_and_is_safe(client):
    log_in(client, "owner@example.kz")
    page = text(client.get("/search?q=%27 OR 1=1 --"))                # SQL injection is just text
    assert "Nothing found." in page and "Aru Flowers" not in page
    page = text(client.get("/search?q=<script>alert(1)</script>"))
    assert "<script>alert(1)</script>" not in page                    # escaped


def test_each_role_searches_only_its_own_parts(client):
    log_in(client, "dana@example.kz")                                 # a manager: no warehouse
    page = text(client.get("/search?q=a"))
    assert 'id="clients"' in page and 'id="products"' not in page
    client.post("/logout")
    log_in(client, "store@example.kz")                                # a storekeeper: only products
    page = text(client.get("/search?q=a"))
    assert 'id="products"' in page and 'id="clients"' not in page and 'id="orders"' not in page


def test_search_field_in_the_header_and_in_russian(client):
    log_in(client, "owner@example.kz")
    assert 'class="nav-search"' in text(client.get("/clients"))
    client.get("/?lang=ru")
    page = text(client.get("/search?q=Aru"))
    assert "Поиск по всему" in page and "Найдено по «Aru»" in page

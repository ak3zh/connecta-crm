"""Checks for several businesses in one account (Almas, Database 2.9)."""
import sqlite3

import pytest

import app as crm
import db
from conftest import count


def log_in(client, login, password="demo1234"):
    crm.app.config["DEMO_MODE"] = False
    return client.post("/login/staff", data={"email": login, "password": password}, follow_redirects=True)


def switch(client, business_id):
    return client.post("/business/switch", data={"business_id": business_id}, follow_redirects=True)


def text(response):
    return response.get_data(as_text=True)


def test_owner_logs_in_with_phone_and_sees_both_businesses(client):
    page = text(log_in(client, "+7 701 000 01 00"))              # the phone of Aida, with spaces
    assert "Logged in as Aida Owner" in page
    assert "Connecta Wholesale" in page and "Aida Print House" in page   # the switcher at the top


def test_lists_show_only_the_chosen_business(client):
    log_in(client, "owner@example.kz")
    assert "Aru Flowers" in text(client.get("/orders"))
    page = text(switch(client, 2))
    assert "You are working in Aida Print House now as Admin" in page
    assert "Getting started" in page                             # a new, empty business
    assert "Aru Flowers" not in text(client.get("/orders"))
    assert "Aru Flowers" not in text(client.get("/orders/new"))
    assert "Roses" not in text(client.get("/orders/new"))
    assert client.get("/orders/5001").status_code == 404           # an order of the other business
    switch(client, 1)
    assert client.get("/orders/5001").status_code == 200


def test_role_is_the_role_in_the_chosen_business(client):
    db.connect().execute("UPDATE business_members SET role = 'Admin' WHERE business_id = 2 AND user_id = 3")
    log_in(client, "timur@example.kz")
    assert client.get("/reports").status_code == 403               # a Manager in the wholesale shop
    switch(client, 2)
    assert client.get("/reports").status_code == 200               # Admin in the print house
    with client.session_transaction() as s:
        assert s["login"]["role"] == "Admin" and s["login"]["business_id"] == 2


def test_cannot_switch_to_a_business_where_you_do_not_work(client):
    log_in(client, "dana@example.kz")
    page = text(switch(client, 2))
    assert "You do not work in this business" in page
    with client.session_transaction() as s:
        assert s["login"]["business_id"] == 1


def test_the_admin_of_his_own_business_does_not_see_the_system_pages(client):
    log_in(client, "dana@example.kz")
    page = text(client.post("/business/new", data={"name": "Dana Flowers"}, follow_redirects=True))
    assert "Dana Flowers&#39; created: 1 row in BUSINESSES" in page
    assert count("SELECT COUNT(*) FROM business_members m JOIN businesses b ON b.business_id = m.business_id "
                 "WHERE b.name = 'Dana Flowers' AND m.user_id = 2 AND m.role = 'Admin'") == 1
    with client.session_transaction() as s:
        assert s["login"]["role"] == "Admin"
    for url in ("/tables", "/sql", "/audit", "/backups", "/check", "/mail"):
        assert client.get(url).status_code == 403, url            # data of every business: only the owner
    assert client.get("/accounts/invite").status_code == 200       # but she can invite people to HER business


def test_add_a_person_with_an_account_and_keep_one_admin(client):
    log_in(client, "owner@example.kz")
    switch(client, 2)
    page = text(client.post("/business/members", data={"login": "dana@example.kz", "role": "Manager"},
                            follow_redirects=True))
    assert "Dana Manager now works here as Manager" in page
    page = text(client.post("/business/members/1/role", data={"role": "Manager"}, follow_redirects=True))
    assert "keep at least one Admin" in page
    page = text(client.post("/business/members/1/remove", follow_redirects=True))
    assert "keep at least one Admin" in page
    assert count("SELECT role FROM business_members WHERE business_id = 2 AND user_id = 1") == "Admin"


def test_a_manager_with_clients_cannot_leave(client):
    log_in(client, "owner@example.kz")
    page = text(client.post("/business/members/2/remove", follow_redirects=True))   # Dana has clients here
    assert "still has clients" in page
    assert count("SELECT COUNT(*) FROM business_members WHERE business_id = 1 AND user_id = 2") == 1


def test_new_client_and_product_belong_to_the_chosen_business(client):
    log_in(client, "owner@example.kz")
    switch(client, 2)
    client.post("/clients/new", data={"full_name": "Corner News Kiosk", "phone": "+77020000001",
                                      "assigned_user_id": "3"})
    client.post("/warehouse/products", data={"product_name": "Astana Daily", "price": "6000",
                                             "stock_quantity": "100", "barcode": ""})
    assert count("SELECT business_id FROM clients WHERE phone = '+77020000001'") == 2
    assert count("SELECT business_id FROM products WHERE product_name = 'Astana Daily'") == 2
    switch(client, 1)
    assert "Astana Daily" not in text(client.get("/warehouse/"))
    assert "Corner News Kiosk" not in text(client.get("/clients"))


def test_database_keeps_businesses_apart(client):
    conn = db.connect()
    conn.execute("INSERT INTO products (product_id, product_name, price, stock_quantity, barcode, business_id) "
                 "VALUES (99, 'Paper', 100, 5, '2000000000992', 2)")
    with pytest.raises(sqlite3.IntegrityError, match="product belongs to another business"):
        conn.execute("INSERT INTO order_items VALUES (100, 5001, 99, 1, 100)")   # print-house paper in a wholesale order
    conn.execute("INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at, business_id) "
                 "VALUES (200, 'Kiosk', '+77020000009', 3, '2026-12-01', 2)")
    with pytest.raises(sqlite3.IntegrityError, match="does not work in the business"):
        conn.execute("INSERT INTO orders VALUES (6000, 200, 2, '2026-12-01', '2026-12-02', 'New', 100)")  # Dana
    with pytest.raises(sqlite3.IntegrityError, match="does not work in the business"):
        conn.execute("INSERT INTO clients (client_id, full_name, phone, assigned_user_id, created_at, business_id) "
                     "VALUES (201, 'Kiosk 2', '+77020000008', 2, '2026-12-01', 2)")
    conn.close()


def test_invite_an_existing_employee_adds_him_to_the_business(client, tmp_path, monkeypatch):
    from features import accounts
    monkeypatch.setattr(accounts, "OUTBOX", str(tmp_path / "outbox"))
    log_in(client, "owner@example.kz")
    switch(client, 2)
    page = text(client.post("/accounts/invite", data={"full_name": "Dana", "email": "dana@example.kz",
                                                      "role": "Warehouse"}, follow_redirects=True))
    assert "already has an account: added to Aida Print House as Warehouse" in page
    assert count("SELECT role FROM business_members WHERE business_id = 2 AND user_id = 2") == "Warehouse"
    assert count("SELECT COUNT(*) FROM users WHERE email = 'dana@example.kz'") == 1    # no second account
    assert len(list((tmp_path / "outbox").glob("*.eml"))) == 1                         # she got an e-mail


def test_new_invited_employee_works_in_the_chosen_business(client, tmp_path, monkeypatch):
    from features import accounts
    monkeypatch.setattr(accounts, "OUTBOX", str(tmp_path / "outbox"))
    log_in(client, "owner@example.kz")
    switch(client, 2)
    client.post("/accounts/invite", data={"full_name": "Marat", "email": "marat@print.kz", "role": "Manager"})
    assert count("SELECT m.business_id FROM business_members m JOIN users u ON u.user_id = m.user_id "
                 "WHERE u.email = 'marat@print.kz'") == 2


def test_my_businesses_page(client):
    log_in(client, "owner@example.kz")
    page = text(client.get("/business"))
    assert "Connecta Wholesale" in page and "Aida Print House" in page and "Create a new business" in page
    assert "Dana Manager" in page                                    # the people of the chosen business


def test_signup_chooses_the_business(client, tmp_path, monkeypatch):
    from features import accounts
    monkeypatch.setattr(accounts, "OUTBOX", str(tmp_path / "outbox"))
    client.post("/signup", data={"full_name": "Kiosk", "email": "kiosk@news.kz", "phone": "+77020000003",
                                 "password": "secret123", "password2": "secret123", "business_id": "2"})
    assert count("SELECT business_id FROM clients WHERE email = 'kiosk@news.kz'") == 2
    assert count("SELECT assigned_user_id FROM clients WHERE email = 'kiosk@news.kz'") == 3   # Timur works there

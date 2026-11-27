"""Role based access and audit behavior."""
from conftest import count
import features.access as access


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as session:
        session["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


def test_demo_mode_guest_sees_pages_but_not_admin_ones(client):
    # The tests run in demo mode (conftest.py): a guest may open the normal pages ...
    for path in ["/orders", "/orders/5003", "/tables", "/database", "/sql"]:
        assert client.get(path).status_code == 200, path
    # ... but the database check and the account archive are only for the Admin
    assert client.get("/check").status_code == 403
    assert client.get("/check/accounts").status_code == 403


def test_anonymous_requests_require_login_outside_demo_mode(client, monkeypatch):
    from app import app as crm_app
    monkeypatch.setitem(crm_app.config, "DEMO_MODE", False)         # the real site: a login is needed
    for path in ["/", "/orders", "/orders/new", "/clients/new", "/tasks", "/tables", "/sql", "/check"]:
        response = client.get(path)
        assert response.status_code == 302 and response.location.endswith("/login"), path
    for path in ["/login", "/warehouse/login", "/warehouse/register"]:
        assert client.get(path).status_code == 200, path            # the ways to get in stay open


def test_manager_cannot_manage_accounts(client):
    log_in(client, "user", 3, "Timur Manager", "Manager")
    assert client.post("/clients/101/delete").status_code == 403
    assert client.post("/clients/101/restore").status_code == 403
    assert client.get("/check/accounts").status_code == 403
    assert client.get("/warehouse/").status_code == 403
    assert client.get("/orders").status_code == 200                 # a manager sees and updates every order


def test_client_and_warehouse_roles_remain_restricted(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    assert client.get("/my/orders").status_code == 200
    assert client.get("/clients").status_code == 403
    assert client.get("/orders/5003").status_code == 403
    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    assert client.get("/warehouse/").status_code == 200
    assert client.get("/clients").status_code == 403
    assert client.get("/orders/new").status_code == 403


def test_admin_menu_contains_database_check_and_archive(client):
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = client.get("/").get_data(as_text=True)
    assert 'href="/check"' in page and 'href="/audit"' in page
    assert 'href="/check/accounts"' in client.get("/check").get_data(as_text=True)   # Account archive button


def test_client_with_too_many_requests_is_banned(client, monkeypatch):
    monkeypatch.setattr(access, "LIMIT", 3)
    monkeypatch.setattr(access, "HITS", {})
    monkeypatch.setattr(access, "BANNED", {})
    log_in(client, "client", 103, "Sunny Cafe", "Client")
    codes = [client.get("/my/orders").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]                        # 4th request: banned
    assert count("SELECT COUNT(*) FROM audit_log WHERE result = 'Banned' AND actor_id = 103") == 2
    assert client.post("/logout").status_code == 302                 # logging out still works during a ban


def row(sql, *params):
    import db
    conn = db.connect()
    found = conn.execute(sql, params).fetchone()
    conn.close()
    return found


def test_audit_sections_results_and_detail(client):
    client.post("/login/staff", data={"email": "dana@example.kz", "password": "wrong"})          # wrong password
    client.post("/orders/new", data={"client_id": "104", "user_id": "3", "order_date": "2026-11-17",
                                     "delivery_date": "2026-11-18", "product_id": "2", "quantity": "10"})  # stock 8
    client.get("/orders/9999")                                                                  # does not exist

    login = row("SELECT * FROM audit_log WHERE action = 'POST /login/staff'")
    assert login["category"] == "Login" and login["result"] == "Login failed" and login["http_status"] == 302
    assert login["detail"] == "Wrong login or password."
    order = row("SELECT * FROM audit_log WHERE action = 'POST /orders/new'")
    assert order["category"] == "Orders" and order["result"] == "DB rejected" and "not enough products" in order["detail"]
    missing = row("SELECT * FROM audit_log WHERE action = 'GET /orders/9999'")
    assert missing["result"] == "Not found" and missing["http_status"] == 404


def test_audit_page_filters_and_sort(client):
    client.post("/login/staff", data={"email": "dana@example.kz", "password": "wrong"})
    client.post("/tasks/1/done")
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = client.get("/audit?category=Login").get_data(as_text=True)
    assert "POST /login/staff" in page and "POST /tasks/1/done" not in page
    page = client.get("/audit?result=OK").get_data(as_text=True)
    assert "POST /tasks/1/done" in page and "POST /login/staff" not in page
    page = client.get("/audit?problems=1&sort=old").get_data(as_text=True)
    assert "POST /login/staff" in page and "POST /tasks/1/done" not in page
    # a value that is not in our lists is ignored (no SQL from the address)
    page = client.get("/audit?category=x';DROP TABLE users;--&sort=bad").get_data(as_text=True)
    assert "DROP" not in page and count("SELECT COUNT(*) FROM users") == 4


def menu(page):
    """The links of the top menu only."""
    return page.split('id="nav-links"')[1].split("nav-right")[0]


def test_client_sees_tracking_but_no_status_buttons(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    page = client.get("/orders/5001").get_data(as_text=True)
    assert 'class="steps' in page and 'name="status"' not in page and "Change status" not in page

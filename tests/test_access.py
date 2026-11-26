"""Role based access and audit behavior."""
from conftest import count
import features.access as access


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as session:
        session["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


def test_not_logged_in_and_removed_pages(client):
    for path in ["/orders", "/orders/5003"]:
        assert client.get(path).status_code == 200
    assert client.get("/clients").status_code == 403
    assert client.get("/check").status_code == 403
    for path in ["/tables", "/database", "/sql", "/tests", "/next", "/reset"]:
        assert client.get(path).status_code == 404
        assert client.post(path).status_code == 404


def test_anonymous_requests_require_login_outside_demo_mode(client):
    from app import app as crm_app
    crm_app.config["DEMO_MODE"] = False
    for path in ["/", "/orders", "/orders/new", "/clients", "/clients/new", "/tasks", "/users"]:
        response = client.get(path)
        assert response.status_code == 302 and response.location.endswith("/login"), path
    assert client.get("/login").status_code == 200
    assert client.get("/warehouse/login").status_code == 200
    assert client.get("/warehouse/register").status_code == 404


def test_manager_can_view_clients_but_cannot_manage_them(client):
    log_in(client, "user", 3, "Timur Manager", "Manager")
    assert client.get("/clients").status_code == 200
    assert "Aru Flowers" in client.get("/clients?q=Aru").get_data(as_text=True)
    assert client.post("/clients/101/delete").status_code == 403
    assert client.post("/clients/101/restore").status_code == 403
    assert client.get("/warehouse/").status_code == 403
    assert client.get("/orders").status_code == 200


def test_client_and_warehouse_roles_remain_restricted(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    assert client.get("/my/orders").status_code == 200
    assert client.get("/clients").status_code == 403
    assert client.get("/orders/5003").status_code == 403
    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    assert client.get("/warehouse/").status_code == 200
    assert client.get("/clients").status_code == 403
    assert client.get("/orders/new").status_code == 403


def test_admin_menu_contains_clients_and_database_check(client):
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = client.get("/").get_data(as_text=True)
    assert 'href="/clients"' in page
    assert 'href="/check"' in page
    for path in ["/tables", "/database", "/sql", "/tests", "/next", "/reset"]:
        assert f'href="{path}"' not in page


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
                                     "product_id": "2", "quantity": "10"})  # stock 8
    client.get("/orders/9999")                                                                  # does not exist

    login = row("SELECT * FROM audit_log WHERE action = 'POST /login/staff'")
    assert login["category"] == "Login" and login["result"] == "Login failed" and login["http_status"] == 302
    assert login["detail"] == "Wrong email or password"
    order = row("SELECT * FROM audit_log WHERE action = 'POST /orders/new'")
    assert order["category"] == "Orders" and order["result"] == "Error" and "not enough stock" in order["detail"]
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

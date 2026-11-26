"""Checks for access rules (Dias). We log in by putting the login into the session directly,
so these tests work even before the login page is added."""


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as s:
        s["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


def test_not_logged_in_everything_is_open(client):
    for url in ["/orders", "/orders/5003", "/tables", "/sql"]:
        assert client.get(url).status_code == 200, url


def test_manager_sees_only_his_orders(client):
    log_in(client, "user", 3, "Timur Manager", "Manager")       # Timur has only order 5003
    assert client.get("/orders").location.endswith("/my/orders")
    page = client.get("/my/orders").get_data(as_text=True)
    assert ">5003<" in page and ">5001<" not in page and ">5002<" not in page
    assert client.get("/orders/5003").status_code == 200
    assert client.get("/orders/5001").status_code == 403         # Dana's order
    assert client.post("/orders/5001/status", data={"status": "Cancelled"}).status_code == 403
    assert client.get("/tables").status_code == 403 and client.get("/sql").status_code == 403


def test_client_sees_only_own_orders(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")       # Aru Flowers has orders 5001 and 5004
    page = client.get("/my/orders").get_data(as_text=True)
    assert ">5001<" in page and ">5004<" in page and ">5003<" not in page
    assert client.get("/orders/5004").status_code == 200
    assert client.get("/orders/5003").status_code == 403         # Sunny Cafe's order
    assert client.get("/").location.endswith(("/me", "/my/orders"))   # home page -> his account (or my orders)
    for url in ["/tables", "/database", "/sql", "/orders/new"]:
        assert client.get(url).status_code == 403, url


def test_admin_sees_everything(client):
    log_in(client, "user", 1, "Aida Owner", "Admin")
    for url in ["/orders", "/orders/5001", "/tables", "/sql"]:
        assert client.get(url).status_code == 200, url


from conftest import count          # noqa: E402
import features.access as access    # noqa: E402


def test_warehouse_staff_see_only_the_warehouse(client):
    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    for url in ["/orders/new", "/tables", "/sql", "/audit"]:
        assert client.get(url).status_code == 403, url


def test_audit_writes_actions_and_denied_pages(client):
    client.post("/tasks/1/done")                                     # a guest action
    log_in(client, "user", 3, "Timur Manager", "Manager")
    client.get("/tables")                                            # denied for a manager
    assert count("SELECT COUNT(*) FROM audit_log WHERE actor_role = 'Guest' AND action = 'POST /tasks/1/done' "
                 "AND result = 'OK'") == 1
    assert count("SELECT COUNT(*) FROM audit_log WHERE actor_role = 'Manager' AND actor_id = 3 "
                 "AND action = 'GET /tables' AND result = 'Denied'") == 1
    assert client.get("/audit").status_code == 403                   # only the Admin sees the audit
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = client.get("/audit").get_data(as_text=True)
    assert "GET /tables" in page and "Denied" in page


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
    assert "POST /login/staff" in page and "POST /tasks/1/done" not in page and "a.category = &#39;Login&#39;" in page
    page = client.get("/audit?result=OK").get_data(as_text=True)
    assert "POST /tasks/1/done" in page and "POST /login/staff" not in page
    page = client.get("/audit?problems=1&sort=old").get_data(as_text=True)
    assert "POST /login/staff" in page and "a.log_id ASC" in page and "POST /tasks/1/done" not in page
    # a value that is not in our lists is ignored (no SQL from the address)
    page = client.get("/audit?category=x';DROP TABLE users;--&sort=bad").get_data(as_text=True)
    assert "DROP" not in page.split("SQL used")[1] and count("SELECT COUNT(*) FROM users") == 4


def menu(page):
    """The links of the top menu only."""
    return page.split('id="nav-links"')[1].split("nav-right")[0]


def test_menu_shows_only_pages_you_may_open(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    links = menu(client.get("/my/orders").get_data(as_text=True))
    assert "My orders" in links
    assert "Reset demo data" not in client.get("/my/orders").get_data(as_text=True)   # closed for a client too
    for hidden in ["/tables", "/sql", "/orders/new", "/database", "/tests", "/next", "/audit", "/check", "/tasks"]:
        assert f'href="{hidden}"' not in links, hidden

    log_in(client, "user", 2, "Dana Manager", "Manager")
    links = menu(client.get("/").get_data(as_text=True))
    assert 'href="/orders/new"' in links and 'href="/tasks"' in links
    for hidden in ['href="/tables"', 'href="/sql"', 'href="/audit"', 'href="/warehouse/"']:
        assert hidden not in links, hidden
    assert client.get("/warehouse/").status_code == 403              # the rule, not only the menu

    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    links = menu(client.get("/warehouse/").get_data(as_text=True))
    assert 'href="/warehouse/"' in links and 'href="/orders"' not in links and 'href="/"' not in links

    log_in(client, "user", 1, "Aida Owner", "Admin")
    links = menu(client.get("/").get_data(as_text=True))
    for shown in ['href="/tables"', 'href="/sql"', 'href="/audit"', 'href="/warehouse/"']:
        assert shown in links, shown


def test_client_sees_tracking_but_no_status_buttons(client):
    log_in(client, "client", 101, "Aru Flowers", "Client")
    page = client.get("/orders/5001").get_data(as_text=True)
    assert 'class="steps' in page and 'name="status"' not in page and "Change status" not in page

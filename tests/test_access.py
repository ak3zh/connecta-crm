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
    assert client.get("/").location.endswith("/my/orders")       # home page -> my orders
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

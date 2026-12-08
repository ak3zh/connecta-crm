"""Checks for security (Dias): only the Admin sees the audit, the ban report, brute-force protection."""
import pytest

import features.access as access
import features.security as security
from conftest import count

WRONG = {"email": "dana@example.kz", "password": "wrong-password"}
RIGHT = {"email": "dana@example.kz", "password": "demo1234"}


@pytest.fixture(autouse=True)
def fresh_counters(monkeypatch):
    """Every test starts with no wrong passwords, no locks and no bans."""
    for name in ["FAILS", "LOCKED"]:
        monkeypatch.setattr(security, name, {})
    monkeypatch.setattr(security, "REPORTED", set())
    monkeypatch.setattr(access, "HITS", {})
    monkeypatch.setattr(access, "BANNED", {})


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as s:
        s["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


def logged_in(client):
    with client.session_transaction() as s:
        return s.get("login")


def text(response):
    return response.get_data(as_text=True)


def test_only_the_admin_sees_the_audit(client):
    for url in ["/audit", "/audit/bans", "/audit?category=Login"]:
        answer = client.get(url)                                     # guest = demo mode: still closed
        assert answer.status_code == 403 and "Only the Admin" in text(answer), url
    log_in(client, "user", 2, "Dana Manager", "Manager")
    assert client.get("/audit/bans").status_code == 403
    log_in(client, "client", 101, "Aru Flowers", "Client")
    assert client.get("/audit").status_code == 403
    log_in(client, "user", 1, "Aida Owner", "Admin")
    assert client.get("/audit").status_code == 200 and client.get("/audit/bans").status_code == 200
    assert client.post("/audit/bans/unlock").status_code == 302      # the Admin may unlock


@pytest.mark.skipif(not hasattr(access, "can_open"), reason="the menu rules come with the new access.py")
def test_menu_shows_audit_and_bans_only_to_the_admin(client):
    page = text(client.get("/"))                                     # guest
    assert 'href="/audit"' not in page and 'href="/audit/bans"' not in page
    assert 'href="/database"' in page                                # the rest of the demo stays open
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = text(client.get("/"))
    assert 'href="/audit"' in page and 'href="/audit/bans"' in page


def test_five_wrong_passwords_lock_the_login(client):
    for _ in range(4):
        client.post("/login/staff", data=WRONG)
    answer = client.post("/login/staff", data=WRONG, follow_redirects=True)
    assert "locked for 5 min." in text(answer)                    # 5th mistake
    assert count("SELECT COUNT(*) FROM audit_log WHERE action = 'LOCK login email dana@example.kz' "
                 "AND result = 'Banned' AND detail LIKE '5 wrong passwords in %'") == 1

    answer = client.post("/login/staff", data=RIGHT)                 # even the RIGHT password does not help now
    assert answer.status_code == 429 and "The password was NOT checked" in text(answer)
    assert logged_in(client) is None
    timur = client.post("/login/staff", data={"email": "timur@example.kz", "password": "demo1234"})
    assert timur.status_code == 302 and logged_in(client)["name"] == "Timur Manager"   # other accounts: no lock


def test_warning_shows_how_many_tries_are_left(client):
    client.post("/login/staff", data=WRONG)
    page = text(client.post("/login/staff", data=WRONG, follow_redirects=True))
    assert "tries left" not in page                                  # 2nd mistake: no warning yet
    page = text(client.post("/login/staff", data=WRONG, follow_redirects=True))
    assert "Wrong password 3 of 5" in page and "2 tries left" in page


def test_lock_ends_after_5_minutes_and_good_login_resets(client, monkeypatch):
    clock = [1_000_000.0]
    monkeypatch.setattr(security, "now", lambda: clock[0])
    for _ in range(5):
        client.post("/login/staff", data=WRONG)
    assert client.post("/login/staff", data=RIGHT).status_code == 429
    clock[0] += 301                                                  # 5 minutes and 1 second later
    assert client.post("/login/staff", data=RIGHT).status_code == 302 and logged_in(client)["name"] == "Dana Manager"
    client.post("/logout")
    for _ in range(4):                                               # 4 more mistakes: the old ones were forgotten
        client.post("/login/staff", data=WRONG)
    assert "email dana@example.kz" not in security.LOCKED


def test_old_mistakes_do_not_count(client, monkeypatch):
    clock = [1_000_000.0]
    monkeypatch.setattr(security, "now", lambda: clock[0])
    for _ in range(4):
        client.post("/login/staff", data=WRONG)
    clock[0] += 301                                                  # the 4 mistakes are older than 5 minutes
    client.post("/login/staff", data=WRONG)
    assert security.LOCKED == {} and len(security.FAILS["email dana@example.kz"]) == 1


def test_client_and_warehouse_logins_are_protected_too(client):
    for _ in range(5):
        client.post("/login/client", data={"phone": "+7701 000 0001", "password": "x"})    # spaces do not help
        client.post("/warehouse/login", data={"email": "STORE@example.kz", "password": "x"})
    assert client.post("/login/client", data={"phone": "+77010000001", "password": "demo1234"}).status_code == 429
    assert client.post("/warehouse/login", data={"email": "store@example.kz", "password": "demo1234"}).status_code == 429
    assert set(security.LOCKED) == {"phone +77010000001", "email store@example.kz"}


def test_unknown_email_is_locked_as_well(client):
    for _ in range(5):
        client.post("/login/staff", data={"email": "nobody@example.kz", "password": "x"})
    assert "email nobody@example.kz" in security.LOCKED              # the answer does not show if the account exists


def test_request_ban_is_reported_with_numbers(client, monkeypatch):
    monkeypatch.setattr(access, "LIMIT", 3)
    log_in(client, "client", 103, "Sunny Cafe", "Client")
    codes = [client.get("/my/orders").status_code for _ in range(6)]
    assert codes == [200, 200, 200, 429, 429, 429]
    assert count("SELECT COUNT(*) FROM audit_log WHERE action = 'BAN client 103'") == 1     # one row per ban
    assert count("SELECT detail FROM audit_log WHERE action = 'BAN client 103'").startswith("4 requests in ")

    client.post("/logout")
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = text(client.get("/audit/bans"))
    assert "Sunny Cafe" in page and "Too many requests" in page and "4 requests in" in page
    assert '<td class="num-col">3</td>' in page                      # 3 tries were blocked during the ban
    assert "Unlock now" in page                                      # the ban is still on


def test_admin_unlocks_a_login(client):
    for _ in range(5):
        client.post("/login/staff", data=WRONG)
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = text(client.get("/audit/bans?kind=passwords"))
    assert "Password guessing" in page and "email dana@example.kz" in page and "Unlock now" in page
    page = text(client.post("/audit/bans/unlock", data={"account": "email dana@example.kz"}, follow_redirects=True))
    assert "unlocked" in page and "ended" in page
    assert count("SELECT COUNT(*) FROM audit_log WHERE action = 'UNLOCK login email dana@example.kz' "
                 "AND actor_role = 'Admin'") == 1
    client.post("/logout")
    assert client.post("/login/staff", data=RIGHT).status_code == 302


def test_report_filter_ignores_bad_values(client):
    log_in(client, "user", 1, "Aida Owner", "Admin")
    page = text(client.get("/audit/bans?kind=x';DROP TABLE audit_log;--"))
    assert "No bans yet" in page and "DROP" not in page


def test_no_sql_blocks_and_team_in_the_team_menu(client):
    log_in(client, "user", 1, "Aida Owner", "Admin")
    for url in ("/", "/orders", "/orders/5001", "/orders/new", "/tasks", "/clients", "/clients/new", "/products/new",
                "/reports", "/business", "/audit/bans", "/login", "/warehouse/register"):
        page = text(client.get(url))
        assert "SQL used" not in page and '<pre class="sql' not in page, url    # no SQL code on these pages
        assert "joined with" not in page, url                                   # and no technical captions
    page = text(client.get("/"))
    assert "team-avatars" not in page                                # no team avatars on Home ...
    menu = page.split('class="nav-menu"')[1].split("</details>")[0]
    assert "Project team" in menu and "Akezhan Bekov" in menu and "Jamalov Dias" in menu   # ... they are in the Team menu

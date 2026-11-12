"""Checks for the login page (Aslanbek): passwords are checked against password_hash."""
from conftest import count


def test_staff_login_and_logout(client):
    page = client.post("/login/staff", data={"email": "dana@example.kz", "password": "demo1234"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Logged in as Dana Manager (Manager)" in page and "Log out" in page
    page = client.post("/logout", follow_redirects=True).get_data(as_text=True)
    assert "Logged out" in page and "Log in" in page


def test_client_login_by_phone(client):
    page = client.post("/login/client", data={"phone": "+77010000003", "password": "demo1234"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Logged in as client Sunny Cafe" in page


def test_wrong_password_is_refused(client):
    for url, data in [("/login/staff", {"email": "dana@example.kz", "password": "wrong"}),
                      ("/login/staff", {"email": "nobody@example.kz", "password": "demo1234"}),
                      ("/login/client", {"phone": "+77010000001", "password": ""})]:
        page = client.post(url, data=data, follow_redirects=True).get_data(as_text=True)
        assert "Wrong login or password" in page and "Log out" not in page, data
    # Green Market has no password_hash (NULL) -> no online account
    page = client.post("/login/client", data={"phone": "+77010000004", "password": "demo1234"},
                       follow_redirects=True).get_data(as_text=True)
    assert "no online account" in page


def test_only_hashes_are_stored(client):
    assert count("SELECT COUNT(*) FROM users WHERE password_hash LIKE 'scrypt:%'") == 4
    assert count("SELECT COUNT(*) FROM users WHERE password_hash LIKE '%demo1234%'") == 0
    assert client.get("/login").status_code == 200

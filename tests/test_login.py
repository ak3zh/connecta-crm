"""Checks for the login page (Aslanbek): staff by email, client by phone, logout."""


def test_staff_login_and_logout(client):
    page = client.post("/login/staff", data={"email": "dana@example.kz"}, follow_redirects=True).get_data(as_text=True)
    assert "Logged in as Dana Manager (Manager)" in page and "Log out" in page
    page = client.post("/logout", follow_redirects=True).get_data(as_text=True)
    assert "Logged out" in page and "Log in" in page


def test_client_login_by_phone(client):
    page = client.post("/login/client", data={"phone": "+77010000003"}, follow_redirects=True).get_data(as_text=True)
    assert "Logged in as client Sunny Cafe" in page


def test_unknown_email_or_phone_is_refused(client):
    page = client.post("/login/staff", data={"email": "nobody@example.kz"}, follow_redirects=True).get_data(as_text=True)
    assert "No user with this email" in page
    page = client.post("/login/client", data={"phone": "+77000000000"}, follow_redirects=True).get_data(as_text=True)
    assert "No client with this phone" in page
    assert client.get("/login").status_code == 200

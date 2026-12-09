"""Checks for accounts by e-mail (Dias): sign up + confirm, invitation of an employee, client password reset."""
import email
import email.policy
import glob
import re
from datetime import timedelta

import pytest

import db
from conftest import count
from features import accounts


@pytest.fixture
def mailbox(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "OUTBOX", str(tmp_path / "outbox"))
    monkeypatch.delenv("SMTP_HOST", raising=False)

    def last_link():
        files = sorted(glob.glob(str(tmp_path / "outbox" / "*.eml")))
        with open(files[-1], "rb") as f:
            text = email.message_from_bytes(f.read(), policy=email.policy.default).get_body(("plain",)).get_content()
        return re.search(r"http://localhost(/\S+)", text).group(1)
    return last_link


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as s:
        s["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


NEW = {"full_name": "Bek Shop", "email": "Bek@Shop.kz", "phone": "+77010000009", "company_name": "",
       "password": "secret123", "password2": "secret123"}


def sign_up(client, **change):
    return client.post("/signup", data={**NEW, **change})


def test_sign_up_saves_a_hash_and_needs_the_e_mail_confirmed(client, mailbox):
    assert sign_up(client).status_code == 302
    row = db.connect().execute("SELECT * FROM clients WHERE email = 'bek@shop.kz'").fetchone()
    assert row["password_hash"].startswith("scrypt:") and row["email_confirmed_at"] is None
    assert row["assigned_user_id"] == 2                       # Dana and Timur have 2 clients each: the first one
    assert count("SELECT COUNT(*) FROM account_tokens WHERE kind = 'client' AND length(token_hash) = 64") == 1
    # the right password, but not confirmed yet -> no login
    answer = client.post("/login/client", data={"phone": "bek@shop.kz", "password": "secret123"})
    assert "/account/resend?email=bek" in answer.location
    with client.session_transaction() as s:
        assert "login" not in s
    # open the link of the e-mail -> confirmed -> the login works, with the e-mail or the phone
    link = mailbox()
    assert link not in str(db.connect().execute("SELECT token_hash FROM account_tokens").fetchall())   # only the hash
    assert client.get(link).location.endswith("/login")
    assert count("SELECT COUNT(*) FROM clients WHERE email = 'bek@shop.kz' AND email_confirmed_at IS NOT NULL") == 1
    for typed in ("bek@shop.kz", "+77010000009"):
        assert client.post("/login/client", data={"phone": typed, "password": "secret123"}).location.endswith("/")
    assert client.get(link).status_code == 400                   # a link works only once


def test_sign_up_rules(client, mailbox):
    assert b"must look like" in sign_up(client, email="no-at-sign").data
    assert b"+7 and 10 digits" in sign_up(client, phone="8701").data
    assert b"not the same" in sign_up(client, password2="other12345").data
    assert b"already exists" in sign_up(client, email="aru@example.kz").data       # UNIQUE e-mail
    assert b"already exists" in sign_up(client, phone="+77010000001").data          # UNIQUE phone
    assert count("SELECT COUNT(*) FROM clients") == 4


def test_old_link_and_too_old_link(client, mailbox, monkeypatch):
    sign_up(client)
    first = mailbox()
    client.post("/account/resend", data={"email": "bek@shop.kz"})
    assert client.get(first).status_code == 400                  # a newer link makes the older one unusable
    second = mailbox()
    later = accounts.now() + timedelta(hours=25)
    monkeypatch.setattr(accounts, "now", lambda: later)
    assert b"too old" in client.get(second).data


def test_resend_answer_is_the_same_for_unknown_e_mails(client, mailbox):
    known = client.post("/account/resend", data={"email": "aru@example.kz"}, follow_redirects=True).data
    unknown = client.post("/account/resend", data={"email": "nobody@x.kz"}, follow_redirects=True).data
    assert accounts.SAME_ANSWER.encode() in known and accounts.SAME_ANSWER.encode() in unknown
    assert count("SELECT COUNT(*) FROM account_tokens") == 0     # aru is confirmed already: nothing sent


def test_sample_accounts_still_log_in(client):
    assert client.post("/login/client", data={"phone": "+77010000001", "password": "demo1234"}).location.endswith("/")
    assert client.post("/login/staff", data={"email": "dana@example.kz", "password": "demo1234"}).location.endswith("/")


def test_admin_invites_an_employee_who_chooses_his_password(client, mailbox):
    log_in(client, "user", 2, "Dana Manager", "Manager")
    assert client.post("/accounts/invite", data={"full_name": "Ali", "email": "ali@x.kz", "role": "Manager"}).status_code == 403
    log_in(client, "user", 1, "Aida Owner", "Admin")
    client.post("/accounts/invite", data={"full_name": "Ali New", "email": "ali@x.kz", "role": "Manager"})
    assert count("SELECT COUNT(*) FROM users WHERE email = 'ali@x.kz' AND role = 'Manager' AND email_confirmed_at IS NULL") == 1
    assert b"waiting" in client.get("/accounts/invite").data
    link = mailbox()
    assert b"Choose your password" in client.get(link).data      # nothing is confirmed by only opening it
    token = re.search(r"token=([\w-]+)", link).group(1)
    assert b"not the same" in client.post("/account/confirm", data={"token": token, "password": "newpass123",
                                                                     "password2": "x"}).data
    client.post("/account/confirm", data={"token": token, "password": "newpass123", "password2": "newpass123"})
    assert client.post("/login/staff", data={"email": "ali@x.kz", "password": "newpass123"}).location.endswith("/")
    assert b"confirmed" in client.get("/accounts/invite").data


def test_admin_invites_a_storekeeper(client, mailbox):
    """The only way to get a warehouse account: the Admin invites (open registration is closed)."""
    log_in(client, "user", 1, "Aida Owner", "Admin")
    client.post("/accounts/invite", data={"full_name": "Erlan Store", "email": "erlan@x.kz", "role": "Warehouse"})
    assert count("SELECT COUNT(*) FROM users u JOIN business_members m ON m.user_id = u.user_id "
                 "WHERE u.email = 'erlan@x.kz' AND m.business_id = 1 AND m.role = 'Warehouse'") == 1
    token = re.search(r"token=([\w-]+)", mailbox()).group(1)
    client.post("/logout")
    client.post("/account/confirm", data={"token": token, "password": "store1234", "password2": "store1234"})
    page = client.post("/warehouse/login", data={"email": "erlan@x.kz", "password": "store1234"}, follow_redirects=True)
    assert "Existing products" in page.get_data(as_text=True)


def test_client_forgot_password(client, mailbox):
    client.post("/account/forgot", data={"email": "ARU@example.kz"})
    link = mailbox()
    token = re.search(r"token=([\w-]+)", link).group(1)
    client.post("/account/reset", data={"token": token, "password": "brandnew1", "password2": "brandnew1"})
    assert client.post("/login/client", data={"phone": "aru@example.kz", "password": "brandnew1"}).location.endswith("/")
    assert client.post("/account/reset", data={"token": token, "password": "again1234", "password2": "again1234"}).status_code == 400


def test_login_page_links_and_no_staff_list_on_the_real_site(client, monkeypatch):
    from app import app as crm_app
    html = client.get("/login").get_data(as_text=True)
    assert 'href="/signup"' in html and 'href="/account/forgot"' in html
    assert "<option" in html                                     # demo: the list of sample accounts
    monkeypatch.setitem(crm_app.config, "DEMO_MODE", False)
    html = client.get("/login").get_data(as_text=True)
    assert "<option" not in html and "owner@example.kz" not in html   # the real site does not show staff e-mails
    assert client.get("/signup").status_code == 200              # a guest can sign up

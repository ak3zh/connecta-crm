"""Checks for the password reset by e-mail (Danil)."""
import email
import email.policy
import glob
import os
import re
import sqlite3
from datetime import timedelta

import pytest

import db
import features.password_reset as reset
from features import mail
from conftest import count


@pytest.fixture(autouse=True)
def demo_mailbox(tmp_path, monkeypatch):
    """Every test: no mail server, the e-mails go to a temporary outbox/ folder."""
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.setattr(reset, "OUTBOX", str(tmp_path / "outbox"))
    return tmp_path / "outbox"


def ask(client, address="dana@example.kz"):
    return client.post("/login/forgot", data={"email": address}, follow_redirects=True).get_data(as_text=True)


def mails(outbox):
    return sorted(glob.glob(os.path.join(str(outbox), "*.eml")))


def token_in(path):
    """The secret link from the e-mail file, like a person clicks it."""
    message = email.message_from_bytes(open(path, "rb").read(), policy=email.policy.default)
    text = message.get_body(preferencelist=("plain",)).get_content()
    return re.search(r"/login/reset\?token=([\w-]+)", text).group(1)


def new_password(client, token, password="NewSecret99", again=None):
    return client.post("/login/reset", data={"token": token, "password": password, "password2": again or password})


def logs_in(client, password, address="dana@example.kz"):
    answer = client.post("/login/staff", data={"email": address, "password": password})
    with client.session_transaction() as s:
        ok = s.get("login") is not None
        s.pop("login", None)
    return ok


def test_login_pages_show_the_link(client):
    assert 'href="/login/forgot"' in client.get("/login").get_data(as_text=True)
    assert 'href="/login/forgot"' in client.get("/warehouse/login").get_data(as_text=True)


def test_guest_can_open_the_reset_pages_without_demo_mode(client, monkeypatch):
    from app import app as crm_app
    monkeypatch.setitem(crm_app.config, "DEMO_MODE", False)       # the real site: other pages need a login
    assert client.get("/tasks").status_code == 302                  # (a normal page goes to /login)
    assert client.get("/login/forgot").status_code == 200           # the person who forgot the password is not logged in
    assert client.get("/login/reset?token=x").status_code == 400    # opens, and says the link is wrong


def test_email_with_a_link_is_sent(client, demo_mailbox):
    page = ask(client)
    assert "If this e-mail belongs to a staff account, a reset link was sent" in page
    [path] = mails(demo_mailbox)
    message = email.message_from_bytes(open(path, "rb").read(), policy=email.policy.default)
    assert message["To"] == "dana@example.kz" and "reset your password" in message["Subject"]
    token = token_in(path)
    assert count("SELECT COUNT(*) FROM password_resets WHERE user_id = 2 AND used_at IS NULL") == 1
    assert count("SELECT token_hash FROM password_resets") == reset.hash_token(token)   # only the HASH is saved
    assert count("SELECT COUNT(*) FROM password_resets WHERE token_hash = ?", token) == 0


def test_unknown_email_gets_the_same_answer(client, demo_mailbox):
    page = ask(client, "nobody@example.kz")
    assert "If this e-mail belongs to a staff account" in page                # nobody learns that it does not exist
    assert mails(demo_mailbox) == [] and count("SELECT COUNT(*) FROM password_resets") == 0


def test_full_reset(client, demo_mailbox):
    ask(client)
    token = token_in(mails(demo_mailbox)[0])
    page = client.get(f"/login/reset?token={token}").get_data(as_text=True)
    assert "Choose a new password" in page and "dana@example.kz" in page
    answer = new_password(client, token)
    assert answer.status_code == 302 and answer.location.endswith("/login")
    assert logs_in(client, "NewSecret99") and not logs_in(client, "demo1234")   # old password does not work
    assert count("SELECT password_hash FROM users WHERE user_id = 2").startswith("scrypt:")
    again = client.get(f"/login/reset?token={token}")
    assert again.status_code == 400 and "already used" in again.get_data(as_text=True)   # only once


@pytest.mark.parametrize("password, again, text", [("short", "short", "at least 8"),
                                                   ("NewSecret99", "OtherSecret99", "not the same")])
def test_bad_new_password_keeps_the_link(client, demo_mailbox, password, again, text):
    ask(client)
    token = token_in(mails(demo_mailbox)[0])
    answer = new_password(client, token, password, again)
    assert answer.status_code == 400 and text in answer.get_data(as_text=True)
    assert count("SELECT COUNT(*) FROM password_resets WHERE used_at IS NULL") == 1   # the link still works
    assert logs_in(client, "demo1234")


def test_link_expires_after_30_minutes(client, demo_mailbox, monkeypatch):
    ask(client)
    token = token_in(mails(demo_mailbox)[0])
    later = reset.now() + timedelta(minutes=31)
    monkeypatch.setattr(reset, "now", lambda: later)
    answer = new_password(client, token)
    assert answer.status_code == 400 and "older than 30 minutes" in answer.get_data(as_text=True)
    assert logs_in(client, "demo1234")


def test_newer_link_replaces_the_older_one(client, demo_mailbox, monkeypatch):
    ask(client)
    first = token_in(mails(demo_mailbox)[0])
    later = reset.now() + timedelta(seconds=2)                                 # another file name
    monkeypatch.setattr(reset, "now", lambda: later)
    ask(client)
    second = token_in(mails(demo_mailbox)[1])
    assert "a newer link was sent" in new_password(client, first).get_data(as_text=True)
    assert new_password(client, second).status_code == 302


def test_wrong_link(client):
    answer = client.get("/login/reset?token=made-up-link")
    assert answer.status_code == 400 and "This link is wrong" in answer.get_data(as_text=True)
    assert client.get("/login/reset").status_code == 400


def test_no_email_spam(client, demo_mailbox, monkeypatch):
    moment = [reset.now()]
    monkeypatch.setattr(reset, "now", lambda: moment[0])
    for _ in range(5):
        moment[0] += timedelta(seconds=2)
        ask(client)
    assert len(mails(demo_mailbox)) == 3 and count("SELECT COUNT(*) FROM password_resets") == 3


def test_the_link_is_not_in_the_audit_log(client, demo_mailbox):
    ask(client)
    token = token_in(mails(demo_mailbox)[0])
    new_password(client, token, "short", "short")                             # a failed try is logged too
    new_password(client, token)
    assert count("SELECT COUNT(*) FROM audit_log WHERE action LIKE '%/login/reset%'") == 2
    assert count("SELECT COUNT(*) FROM audit_log WHERE action LIKE '%' || ? || '%' "
                 "OR detail LIKE '%' || ? || '%'", token, token) == 0


class FakeSMTP:
    """Stands in for a real mail server."""
    sent, fail = [], False

    def __init__(self, host, port, timeout, context=None):
        self.host, self.port = host, port

    def __enter__(self):
        if FakeSMTP.fail:
            raise OSError("connection refused")
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        pass

    def send_message(self, message, from_addr=None):
        FakeSMTP.sent.append(message)


def test_real_mail_server(client, demo_mailbox, monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.kz")
    monkeypatch.setattr(mail, "DEMO_DOMAINS", ())        # pretend dana@example.kz is a real mailbox
    monkeypatch.setattr(reset.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(FakeSMTP, "sent", [])
    monkeypatch.setattr(FakeSMTP, "fail", False)
    ask(client)
    [message] = FakeSMTP.sent
    assert message["To"] == "dana@example.kz" and "/login/reset?token=" in message.get_body(("plain",)).get_content()
    assert mails(demo_mailbox) == []                                           # nothing in the demo outbox


def test_mail_server_down_keeps_no_link(client, monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.kz")
    monkeypatch.setattr(mail, "DEMO_DOMAINS", ())
    monkeypatch.setattr(reset.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(FakeSMTP, "fail", True)
    page = ask(client)
    assert "could not be sent" in page
    assert count("SELECT COUNT(*) FROM password_resets") == 0                 # ROLLBACK: no link nobody got


def test_warehouse_employee_goes_back_to_the_warehouse_login(client, demo_mailbox):
    ask(client, "store@example.kz")
    answer = new_password(client, token_in(mails(demo_mailbox)[0]))
    assert answer.location.endswith("/warehouse/login")


def test_reset_ends_the_password_lock(client, demo_mailbox, monkeypatch):
    security = pytest.importorskip("features.security")
    monkeypatch.setattr(security, "LOCKED", {})
    monkeypatch.setattr(security, "FAILS", {})
    for _ in range(5):
        client.post("/login/staff", data={"email": "dana@example.kz", "password": "wrong"})
    assert "email dana@example.kz" in security.LOCKED
    ask(client)
    new_password(client, token_in(mails(demo_mailbox)[0]))
    assert "email dana@example.kz" not in security.LOCKED and logs_in(client, "NewSecret99")


def test_database_rules_of_the_table(client):
    conn = db.connect()
    for sql in ["INSERT INTO password_resets (user_id, token_hash, created_at, expires_at) "
                "VALUES (2, 'short', '2026-11-26 10:00:00', '2026-11-26 10:30:00')",          # not 64 characters
                "INSERT INTO password_resets (user_id, token_hash, created_at, expires_at) "
                f"VALUES (2, '{'a' * 64}', '2026-11-26 10:00:00', '2026-11-26 09:00:00')",   # ends before it starts
                "INSERT INTO password_resets (user_id, token_hash, created_at, expires_at) "
                f"VALUES (777, '{'b' * 64}', '2026-11-26 10:00:00', '2026-11-26 10:30:00')"]:  # no such user
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql)
    conn.close()

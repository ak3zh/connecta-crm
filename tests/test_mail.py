"""Checks for real e-mails (Dias): one mail module, Gmail settings, the owner's Mail page, order news for clients.
No test sends a real e-mail: a fake mail server (FakeSMTP) stands in for Gmail."""
import email
import email.policy
import os
import smtplib
import ssl
import subprocess
import sys

import pytest

import app as crm
import db
from features import mail


class FakeSMTP:
    """Stands in for smtp.gmail.com: remembers what was done."""
    sent, calls, fail = [], [], None

    def __init__(self, host, port, timeout=None, context=None):
        FakeSMTP.calls.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, context=None):
        FakeSMTP.calls.append(("starttls",))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user, password))
        if FakeSMTP.fail:
            raise FakeSMTP.fail

    def send_message(self, message, from_addr=None):
        FakeSMTP.calls.append(("from", from_addr))
        FakeSMTP.sent.append(message)


@pytest.fixture
def gmail(monkeypatch):
    """.env with a Gmail account (the app password as Google shows it: with spaces)."""
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "connecta.demo@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "abcd efgh ijkl mnop")
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setattr(FakeSMTP, "sent", [])
    monkeypatch.setattr(FakeSMTP, "calls", [])
    monkeypatch.setattr(FakeSMTP, "fail", None)
    monkeypatch.setattr(mail.threading, "Thread", Instant)       # order news: no background thread in a test
    return FakeSMTP


class Instant:
    def __init__(self, target, args, daemon):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


def as_owner(client):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/staff", data={"email": "owner@example.kz", "password": "demo1234"})


def test_gmail_settings_and_a_real_send(gmail):
    s = mail.settings()
    assert s["password"] == "abcdefghijklmnop"                    # spaces of the app password are removed
    assert s["sender"] == "Connecta CRM <connecta.demo@gmail.com>" # Gmail sends only from the logged-in address
    assert mail.send(mail.build("friend@gmail.com", "Friend", "hi", "Hello")) == "smtp"
    assert gmail.calls == [("connect", "smtp.gmail.com", 587), ("starttls",),
                           ("login", "connecta.demo@gmail.com", "abcdefghijklmnop"),   # encrypted BEFORE the login
                           ("from", "connecta.demo@gmail.com")]
    [message] = gmail.sent
    assert message["To"] == "friend@gmail.com" and message["From"] == "Connecta CRM <connecta.demo@gmail.com>"


def test_port_465_uses_ssl_without_starttls(gmail, monkeypatch):
    monkeypatch.setenv("SMTP_PORT", "465")
    mail.send(mail.build("friend@gmail.com", "Friend", "hi", "Hello"))
    assert ("starttls",) not in gmail.calls and gmail.calls[0] == ("connect", "smtp.gmail.com", 465)


def test_sample_addresses_never_leave_the_computer(gmail):
    result = mail.send(mail.build("dana@example.kz", "Dana", "hi", "Hello"))
    assert result.endswith(".eml") and gmail.sent == []            # kept in outbox/, not sent to a stranger


def test_no_mail_server_writes_to_outbox():
    path = mail.send(mail.build("friend@gmail.com", "Friend", "hi", "Hello"))
    with open(path, "rb") as f:
        message = email.message_from_bytes(f.read(), policy=email.policy.default)
    assert message["To"] == "friend@gmail.com" and "Hello" in message.get_body(("plain",)).get_content()


def test_wrong_app_password_is_explained(gmail):
    gmail.fail = smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
    with pytest.raises(smtplib.SMTPAuthenticationError) as error:
        mail.send(mail.build("friend@gmail.com", "Friend", "hi", "Hello"))
    assert "APP password" in mail.explain(error.value)
    assert mail.RECENT[0]["how"] == "error"


def test_mail_page_only_for_the_owner_and_hides_the_password(client, gmail):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/staff", data={"email": "dana@example.kz", "password": "demo1234"})
    assert client.get("/mail").status_code == 403
    client.post("/logout")
    as_owner(client)
    page = client.get("/mail").get_data(as_text=True)
    assert "smtp.gmail.com" in page and "••••" in page and "abcd" not in page


def test_owner_sends_a_test_email(client, gmail):
    as_owner(client)
    page = client.post("/mail/test", data={"to": "me@gmail.com"}, follow_redirects=True).get_data(as_text=True)
    assert "Test e-mail sent to me@gmail.com" in page and gmail.sent[0]["To"] == "me@gmail.com"
    gmail.fail = smtplib.SMTPAuthenticationError(535, b"no")
    page = client.post("/mail/test", data={"to": "me@gmail.com"}, follow_redirects=True).get_data(as_text=True)
    assert "NOT sent" in page and "APP password" in page


def confirmed_client_with_real_email():
    conn = db.connect()
    conn.execute("UPDATE clients SET email = 'aru.flowers@gmail.com' WHERE client_id = 101")
    conn.close()


def test_client_gets_an_email_about_his_order(client, gmail):
    confirmed_client_with_real_email()
    client.post("/orders/new", data={"client_id": "101", "user_id": "2", "order_date": "2026-12-03",
                                     "delivery_date": "2026-12-05", "product_id": "4", "quantity": "2"})
    client.post("/orders/5005/status", data={"status": "Paid"})
    subjects = [m["Subject"] for m in gmail.sent]
    assert subjects == ["Connecta CRM: order 5005 – New", "Connecta CRM: order 5005 – Paid"]
    body = gmail.sent[1].get_body(("plain",)).get_content()
    assert "Coffee beans 1kg × 2" in body and "19,000 ₸" in body and "Connecta Wholesale" in body


def test_no_order_email_without_a_confirmed_email_or_when_turned_off(client, gmail, monkeypatch):
    client.post("/orders/new", data={"client_id": "104", "user_id": "3", "order_date": "2026-12-03",
                                     "delivery_date": "2026-12-05", "product_id": "4", "quantity": "1"})
    assert gmail.sent == []                                       # Green Market has no e-mail
    confirmed_client_with_real_email()
    monkeypatch.setenv("NOTIFY_CLIENTS", "0")
    client.post("/orders/5001/status", data={"status": "Paid"})
    assert gmail.sent == []


def test_a_mail_problem_never_breaks_the_order(client, gmail):
    confirmed_client_with_real_email()
    gmail.fail = OSError("no internet")
    answer = client.post("/orders/new", data={"client_id": "101", "user_id": "2", "order_date": "2026-12-03",
                                              "delivery_date": "2026-12-05", "product_id": "4", "quantity": "1"})
    assert answer.location.endswith("/orders/5005")               # the order is saved anyway


def test_signup_confirmation_goes_through_gmail(client, gmail):
    client.post("/signup", data={"full_name": "Bek Shop", "email": "bek.shop@gmail.com", "phone": "+77010000009",
                                 "password": "secret123", "password2": "secret123"})
    [message] = gmail.sent
    assert message["To"] == "bek.shop@gmail.com" and "/account/confirm?token=" in message.get_body(("plain",)).get_content()


def test_site_url_is_used_in_links(client, gmail, monkeypatch):
    monkeypatch.setenv("SITE_URL", "https://crm.connecta.kz/")
    client.post("/signup", data={"full_name": "Bek Shop", "email": "bek.shop@gmail.com", "phone": "+77010000009",
                                 "password": "secret123", "password2": "secret123"})
    assert "https://crm.connecta.kz/account/confirm?token=" in gmail.sent[0].get_body(("plain",)).get_content()


def test_command_line_explains_usage():
    root = os.path.dirname(os.path.dirname(os.path.abspath(mail.__file__)))
    result = subprocess.run([sys.executable, "-m", "features.mail"], cwd=root, capture_output=True, text=True)
    assert result.returncode == 2 and "Usage: cd src && ../.venv/bin/python -m features.mail you@gmail.com" in result.stdout


def test_a_not_real_address_is_stopped_before_gmail(gmail):
    with pytest.raises(smtplib.SMTPRecipientsRefused) as error:
        mail.send(mail.build("твоя.почта@gmail.com", "Friend", "hi", "Hello"))
    assert gmail.calls == []                                      # nothing was sent to the mail server
    assert "Latin letters" in mail.explain(error.value)
    assert mail.valid_address("aru.flowers+crm@gmail.com") and not mail.valid_address("name@gmail")


def test_command_line_refuses_the_sample_address():
    root = os.path.dirname(os.path.dirname(os.path.abspath(mail.__file__)))
    result = subprocess.run([sys.executable, "-m", "features.mail", "твоя.почта@gmail.com"], cwd=root,
                            capture_output=True, text=True, env={**os.environ, "SMTP_HOST": ""})
    assert result.returncode == 2 and "is not a real e-mail address" in result.stdout


def test_the_server_certificate_is_checked(gmail):
    contexts = []
    gmail.starttls = lambda self, context=None: contexts.append(context)
    mail.send(mail.build("friend@gmail.com", "Friend", "hi", "Hello"))
    [context] = contexts
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert "closed the connection" in mail.explain(smtplib.SMTPServerDisconnected("Connection unexpectedly closed"))


def test_sender_written_without_brackets_still_works(gmail, monkeypatch):
    monkeypatch.setenv("SMTP_FROM", "Connecta CRM connecta.demo@gmail.com")      # no < > – a usual mistake in .env
    assert mail.settings()["sender"] == "Connecta CRM <connecta.demo@gmail.com>"
    mail.send(mail.build("friend@gmail.com", "Friend", "hi", "Hello"))
    assert gmail.sent[0]["From"] == "Connecta CRM <connecta.demo@gmail.com>"
    assert mail.sender_line("", "a@gmail.com") == "Connecta CRM <a@gmail.com>"
    assert mail.sender_line("Shop <shop@gmail.com>", "a@gmail.com") == "Shop <shop@gmail.com>"


def test_diagnose_says_which_step_fails_and_hides_the_password(gmail):
    lines = []
    assert mail.diagnose("friend@gmail.com", out=lines.append)
    assert "3) login .............. ok (the app password is right)" in lines and "16 characters" in lines[1]
    gmail.fail = smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
    lines.clear()
    assert not mail.diagnose("friend@gmail.com", out=lines.append)
    assert any(line.startswith("FAILED at step 3) login") for line in lines)
    assert not any("abcd" in line for line in lines)                 # the password is never printed

"""Checks for a new password by e-mail (Danil): "password changed" e-mail after a reset, and the
Change password page for a logged-in person (staff and clients)."""
import email
import email.policy
import glob
import os
import re

import pytest
from werkzeug.security import check_password_hash

import app as crm
import db
import features.password_reset as reset


@pytest.fixture(autouse=True)
def mailbox(tmp_path, monkeypatch):
    monkeypatch.setattr(reset, "OUTBOX", str(tmp_path / "outbox"))
    return tmp_path / "outbox"


def mails(folder):
    result = []
    for path in sorted(glob.glob(os.path.join(str(folder), "*.eml"))):
        with open(path, "rb") as f:
            result.append(email.message_from_bytes(f.read(), policy=email.policy.default))
    return result


def password_hash(table, key, value):
    conn = db.connect()
    row = conn.execute(f"SELECT password_hash FROM {table} WHERE {key} = ?", (value,)).fetchone()
    conn.close()
    return row[0]


def log_in_staff(client, email_="dana@example.kz", password="demo1234"):
    crm.app.config["DEMO_MODE"] = False
    return client.post("/login/staff", data={"email": email_, "password": password})


def change(client, current="demo1234", new="NewSecret99", again=None):
    return client.post("/account/password", data={"current": current, "password": new,
                                                  "password2": again or new}, follow_redirects=True)


def test_reset_sends_a_password_changed_email(client, mailbox):
    client.post("/login/forgot", data={"email": "dana@example.kz"})
    [link_mail] = mails(mailbox)
    token = re.search(r"token=([\w-]+)", link_mail.get_body(("plain",)).get_content()).group(1)
    page = client.post("/login/reset", data={"token": token, "password": "NewSecret99", "password2": "NewSecret99"},
                       follow_redirects=True).get_data(as_text=True)
    assert "We also sent an e-mail that the password was changed" in page
    notice = mails(mailbox)[-1]
    assert notice["Subject"] == "Connecta CRM: your password was changed" and notice["To"] == "dana@example.kz"
    assert "NOT you" in notice.get_body(("plain",)).get_content()


def test_staff_changes_his_password(client, mailbox):
    log_in_staff(client)
    page = change(client).get_data(as_text=True)
    assert "Your password was changed" in page and "We sent an e-mail about it to dana@example.kz" in page
    assert check_password_hash(password_hash("users", "user_id", 2), "NewSecret99")
    assert mails(mailbox)[-1]["Subject"] == "Connecta CRM: your password was changed"
    client.post("/logout")
    assert "Logged in as Dana" in log_in_staff(client, password="NewSecret99").get_data(as_text=True) or \
        client.get("/").status_code == 200


@pytest.mark.parametrize("current, new, again, words", [
    ("wrong-one", "NewSecret99", None, "current password is wrong"),
    ("demo1234", "short", None, "at least 8 characters"),
    ("demo1234", "NewSecret99", "Other12345", "not the same"),
    ("demo1234", "demo1234", None, "same as the current one"),
])
def test_bad_new_password_changes_nothing(client, current, new, again, words):
    log_in_staff(client)
    before = password_hash("users", "user_id", 2)
    answer = change(client, current, new, again)
    assert answer.status_code == 400 and words in answer.get_data(as_text=True)
    assert password_hash("users", "user_id", 2) == before


def test_warehouse_and_client_can_change_too(client):
    log_in_staff(client, "store@example.kz")
    assert client.get("/account/password").status_code == 200
    client.post("/logout")
    client.post("/login/client", data={"phone": "+77010000001", "password": "demo1234"})
    assert "Your password was changed" in change(client).get_data(as_text=True)
    assert check_password_hash(password_hash("clients", "client_id", 101), "NewSecret99")


def test_change_password_needs_a_login(client):
    crm.app.config["DEMO_MODE"] = False
    assert client.get("/account/password").status_code == 302

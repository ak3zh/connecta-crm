"""Checks for the site on a server in the internet (PythonAnywhere): wsgi.py, SECRET_KEY, safe cookies, mail without threads."""
import importlib
import os
import subprocess
import sys

import app as crm
import db
from conftest import sqlite_only
from features import mail

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")


@sqlite_only                                                       # checks the SQLite file connecta.db
def test_wsgi_gives_the_app_and_builds_the_database(client):
    os.remove(db.DB_PATH)
    module = importlib.reload(importlib.import_module("wsgi"))
    assert module.application is crm.app
    assert os.path.exists(db.DB_PATH)                              # built on the first start


def test_secret_key_and_cookies_come_from_env():
    code = ("import app; c = app.app.config; "
            "print(app.app.secret_key, c['SESSION_COOKIE_SECURE'], c['SESSION_COOKIE_HTTPONLY'], c['SESSION_COOKIE_SAMESITE'])")
    env = {**os.environ, "SECRET_KEY": "test-key-123", "SITE_URL": "https://connecta.pythonanywhere.com",
           "DATABASE_URL": "", "SMTP_HOST": ""}
    out = subprocess.run([sys.executable, "-c", code], cwd=SRC, env=env, capture_output=True, text=True)
    assert out.stdout.split() == ["test-key-123", "True", "True", "Lax"], out.stderr
    env["SECRET_KEY"] = ""; env["SITE_URL"] = ""                   # empty wins over .env
    out = subprocess.run([sys.executable, "-c", code], cwd=SRC, env=env, capture_output=True, text=True)
    key, secure = out.stdout.split()[:2]
    assert len(key) == 64 and secure == "False"                    # locally: random key, http cookie


class FakeSMTP:
    sent = []

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, context=None):
        pass

    def login(self, user, password):
        pass

    def send_message(self, message, from_addr=None):
        FakeSMTP.sent.append(message["Subject"])


def test_order_mail_without_threads(client, monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_USER", "crm@gmail.com")
    monkeypatch.setenv("MAIL_BACKGROUND", "0")
    monkeypatch.setattr(mail.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(FakeSMTP, "sent", [])

    def no_threads(*args, **kwargs):
        raise AssertionError("PythonAnywhere: no threads in a web app")
    monkeypatch.setattr(mail.threading, "Thread", no_threads)
    conn = db.connect()
    conn.execute("UPDATE clients SET email = 'aru.flowers@gmail.com' WHERE client_id = 101")
    conn.close()
    client.post("/orders/5004/status", data={"status": "Paid"})
    assert FakeSMTP.sent == ["Connecta CRM: order 5004 – Paid"]


def test_no_secrets_in_git():
    """Real passwords live only in .env: it is in .gitignore and not in git; .env.example has only placeholders."""
    ignored = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read().split()
    for name in (".env", "connecta.db", "outbox/", "backups/"):
        assert name in ignored, name
    try:
        tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):            # a copy of the project without git: nothing to check
        tracked = []
    assert ".env" not in tracked and "connecta.db" not in tracked
    import re
    for line in open(os.path.join(ROOT, ".env.example"), encoding="utf-8"):
        line = line.strip()
        assert not line or line.startswith("#"), line           # every setting is commented out
        assert not re.search(r"\b[a-z]{4} [a-z]{4} [a-z]{4} [a-z]{4}\b", line), line   # no Gmail app password
        assert not re.search(r"\b[0-9a-f]{32,}\b", line), line   # no real SECRET_KEY

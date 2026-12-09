"""Password reset by e-mail – Danil (Testing, Analytics & Integration).

"Forgot password?" on the Log in pages:
  1) the employee types his e-mail;
  2) the CRM makes a random secret link and sends it to this e-mail
     (the database keeps only the SHA-256 HASH of the link – like the password itself);
  3) the link works 30 minutes and only ONCE; a newer link makes the older ones unusable;
  4) on the link page he types the new password twice -> USERS.password_hash is replaced
     (the new password is saved only as a hash) and the link is marked as used, in ONE transaction.

The answer on the page is always the same ("if this e-mail belongs to an account ..."),
so nobody can find out which e-mails are real. At most 3 links per account in 15 minutes (no e-mail spam).

How the e-mail is sent (features/mail.py, the same for the whole CRM):
  - a mail server is set (SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM) -> a real e-mail,
    e.g. Gmail with an app password (docs/guides/MAIL_SETUP_RU.txt);
  - no mail server (the class demo, no internet) -> the e-mail is saved as a file in the folder outbox/
    of the project. Double-click the .eml file: it opens in Mail / Outlook like a normal e-mail.

New password (week of 2026-12-03):
  - after a reset the person gets a second e-mail "your password was changed" – if it was not him,
    he knows at once (like Google and banks do);
  - a logged-in person (staff or client) can set a new password himself: /account/password asks for the
    CURRENT password first, then the new one twice. Only the new hash is saved, and the same e-mail is sent.
"""
import hashlib
import html
import os
import re
import secrets
import smtplib
import sqlite3
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import formatdate

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from features.i18n import translate as tr

try:
    from features import mail                        # one place for every e-mail (Gmail etc.)
except ImportError:
    mail = None

bp = Blueprint("password_reset", __name__)

# A person who forgot the password is NOT logged in: these pages must open without a login
try:
    from features import access
    access.ALWAYS_OPEN.update({"password_reset.forgot", "password_reset.reset"})
    access.ANY_LOGIN.add("password_reset.change")    # every logged-in person may change his own password
except (ImportError, AttributeError):
    pass

LINK_MINUTES = 30                        # the link works 30 minutes
MAX_LINKS, LINK_WINDOW_MINUTES = 3, 15   # at most 3 links per account in 15 minutes
MIN_PASSWORD = 8
OUTBOX = os.path.join(db.ROOT, "outbox")
TIME = "%Y-%m-%d %H:%M:%S"
SAME_ANSWER = (f"If this e-mail belongs to a staff account, a reset link was sent to it. "
               f"The link works {LINK_MINUTES} minutes and only once.")


def now():
    return datetime.now()                # one place, so the tests can move the clock


def stamp(moment):
    return moment.strftime(TIME)


def hash_token(token):
    """SHA-256 of the secret link: 64 hex characters. The link itself is never saved."""
    return hashlib.sha256(token.encode()).hexdigest()


def mail_server():
    return os.environ.get("SMTP_HOST")    # None = no mail server: write the e-mail to outbox/


@bp.app_context_processor
def reset_link():
    """The Log in pages show "Forgot password?" only when this file is there (password_reset_link is defined);
    the top bar shows "Change password" to a logged-in person."""
    return {"password_reset_link": url_for("password_reset.forgot"),
            "change_password_link": url_for("password_reset.change")}


def full_link(endpoint, **values):
    """A full link for the e-mail (SITE_URL from .env wins, see features/mail.py)."""
    if mail is not None:
        return mail.link(endpoint, **values)
    return url_for(endpoint, _external=True, **values)


def send_email(to, name, link):
    """Send the reset e-mail. Returns 'smtp' (a real e-mail) or the path of the .eml file in outbox/."""
    message = EmailMessage()
    message["Subject"] = "Connecta CRM: reset your password"
    message["From"] = os.environ.get("SMTP_FROM", "Connecta CRM <no-reply@connecta.local>")
    message["To"] = to
    message["Date"] = formatdate(localtime=True)
    message.set_content(
        f"Hello {name},\n\n"
        f"somebody (we hope it was you) asked to reset the password of your Connecta CRM account.\n\n"
        f"Open this link to choose a new password:\n{link}\n\n"
        f"The link works {LINK_MINUTES} minutes and only once.\n"
        f"If you did not ask for it, just ignore this e-mail - your password stays the same.\n\n"
        f"Connecta CRM")
    message.add_alternative(
        f'<p>Hello {html.escape(name)},</p>'
        f'<p>somebody (we hope it was you) asked to reset the password of your Connecta CRM account.</p>'
        f'<p><a href="{html.escape(link)}" style="display:inline-block;padding:10px 18px;background:#2563eb;'
        f'color:#fff;border-radius:8px;text-decoration:none">Choose a new password</a></p>'
        f'<p style="color:#555">The link works {LINK_MINUTES} minutes and only once. If you did not ask for it, '
        f'just ignore this e-mail &ndash; your password stays the same.</p><p>Connecta CRM</p>', subtype="html")

    if mail is not None:
        return mail.send(message, outbox=OUTBOX)
    if mail_server():
        with smtplib.SMTP(mail_server(), int(os.environ.get("SMTP_PORT", "587")), timeout=10) as smtp:
            if os.environ.get("SMTP_STARTTLS", "1") == "1":
                smtp.starttls()                         # encrypt the connection before the password is sent
            if os.environ.get("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            smtp.send_message(message)
        return "smtp"
    os.makedirs(OUTBOX, exist_ok=True)
    safe_to = re.sub(r"[^A-Za-z0-9@._-]", "_", to)        # a safe file name
    path = os.path.join(OUTBOX, f"{now():%Y-%m-%d_%H-%M-%S}_{safe_to}.eml")
    with open(path, "wb") as f:
        f.write(bytes(message))
    return path


@bp.route("/login/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        conn = db.connect()
        user = conn.execute("SELECT user_id, full_name, email FROM users WHERE lower(email) = ?", (email,)).fetchone()
        if user is not None:
            since = stamp(now() - timedelta(minutes=LINK_WINDOW_MINUTES))
            recent = conn.execute("SELECT COUNT(*) FROM password_resets WHERE user_id = ? AND created_at > ?",
                                  (user["user_id"], since)).fetchone()[0]
            if recent < MAX_LINKS:
                token = secrets.token_urlsafe(32)        # 43 random characters: impossible to guess
                created = now()
                conn.execute("BEGIN")
                try:
                    # Older links of this account stop working: only the newest link is valid
                    conn.execute("UPDATE password_resets SET used_at = ? WHERE user_id = ? AND used_at IS NULL",
                                 (stamp(created), user["user_id"]))
                    conn.execute("INSERT INTO password_resets (user_id, token_hash, created_at, expires_at) "
                                 "VALUES (?, ?, ?, ?)", (user["user_id"], hash_token(token), stamp(created),
                                                         stamp(created + timedelta(minutes=LINK_MINUTES))))
                    # The token goes in the query string (?token=...), not in the path: the audit log saves only the path
                    send_email(user["email"], user["full_name"], full_link("password_reset.reset", token=token))
                    conn.execute("COMMIT")
                except (OSError, smtplib.SMTPException, sqlite3.Error) as e:
                    conn.execute("ROLLBACK")             # the e-mail was not sent: do not keep a link nobody got
                    current_app.logger.warning("Password reset e-mail not sent: %s", e)
                    conn.close()
                    flash("The e-mail could not be sent (the mail server did not answer). Try again later.", "error")
                    return redirect(url_for("password_reset.forgot"))
        conn.close()
        flash(SAME_ANSWER, "ok")                         # the same answer for real and unknown e-mails
        return redirect(url_for("password_reset.forgot"))
    return render_template("password_forgot.html", minutes=LINK_MINUTES, demo_mail=mail_server() is None,
                           max_links=MAX_LINKS, window=LINK_WINDOW_MINUTES)


def find_link(conn, token):
    """The reset row for this link and why it cannot be used (None = it can be used)."""
    row = conn.execute("SELECT r.reset_id, r.user_id, r.expires_at, r.used_at, u.email, u.full_name, u.role "
                       "FROM password_resets r JOIN users u ON u.user_id = r.user_id WHERE r.token_hash = ?",
                       (hash_token(token),)).fetchone() if token else None
    if row is None:
        return None, "This link is wrong. Copy the whole link from the e-mail, or ask for a new one."
    if row["used_at"] is not None:
        return row, "This link was already used, or a newer link was sent. Ask for a new one if you need it."
    if row["expires_at"] <= stamp(now()):
        return row, f"This link is older than {LINK_MINUTES} minutes and does not work any more. Ask for a new one."
    return row, None


@bp.route("/login/reset", methods=["GET", "POST"])
def reset():
    token = request.values.get("token", "")
    conn = db.connect()
    link, problem = find_link(conn, token)
    if problem:
        conn.close()
        return render_template("password_reset.html", problem=problem, token=None), 400
    error = None
    if request.method == "POST":
        password, again = request.form.get("password", ""), request.form.get("password2", "")
        if len(password) < MIN_PASSWORD:
            error = f"The new password must have at least {MIN_PASSWORD} characters."
        elif password != again:
            error = "The two passwords are not the same."
        else:
            conn.execute("BEGIN")                        # new password + link used: together or not at all
            conn.execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                         (generate_password_hash(password), link["user_id"]))
            conn.execute("UPDATE password_resets SET used_at = ? WHERE user_id = ? AND used_at IS NULL",
                         (stamp(now()), link["user_id"]))
            conn.execute("COMMIT")
            conn.close()
            unlock(link["email"])
            told = tell_password_changed(link["email"], link["full_name"])
            flash(f"Password changed for {link['email']}. Only its hash was saved. You can log in now."
                  + (" We also sent an e-mail that the password was changed." if told else ""), "ok")
            warehouse = link["role"] == "Warehouse" and "warehouse.login" in current_app.view_functions
            return redirect(url_for("warehouse.login" if warehouse else "login.login_page"))
    conn.close()
    return render_template("password_reset.html", problem=None, token=token, email=link["email"],
                           error=error, min_password=MIN_PASSWORD), (400 if error else 200)


def tell_password_changed(to, name):
    """The second e-mail: "your password was changed". If it fails, the new password still works."""
    message = EmailMessage()
    message["Subject"] = "Connecta CRM: your password was changed"
    message["From"] = os.environ.get("SMTP_FROM", "Connecta CRM <no-reply@connecta.local>")
    message["To"] = to
    message["Date"] = formatdate(localtime=True)
    when = now().strftime("%d.%m.%Y %H:%M")
    message.set_content(
        f"Hello {name},\n\nthe password of your Connecta CRM account was changed on {when}.\n\n"
        f"If it was you, everything is fine. If it was NOT you, open \"Forgot password?\" on the login page "
        f"at once and choose a new password, and tell the owner of the CRM.\n\nConnecta CRM")
    message.add_alternative(
        f"<p>Hello {html.escape(name)},</p><p>the password of your Connecta CRM account was changed on "
        f"<strong>{when}</strong>.</p><p>If it was you, everything is fine. If it was <strong>not</strong> you, "
        f"open &laquo;Forgot password?&raquo; on the login page at once and choose a new password.</p>"
        f"<p>Connecta CRM</p>", subtype="html")
    try:
        if mail is not None:
            mail.send(message, outbox=OUTBOX)
        else:
            os.makedirs(OUTBOX, exist_ok=True)
            with open(os.path.join(OUTBOX, f"{now():%Y-%m-%d_%H-%M-%S}_changed.eml"), "wb") as f:
                f.write(bytes(message))
        return True
    except (OSError, smtplib.SMTPException) as e:
        current_app.logger.warning("'Password changed' e-mail not sent: %s", e)
        return False


@bp.route("/account/password", methods=["GET", "POST"])
def change():
    """A logged-in person sets a new password: the current one first (somebody at an open laptop cannot do it)."""
    login = session.get("login")
    if not login:
        flash("Log in first.", "error")
        return redirect(url_for("login.login_page"))
    table, key = ("users", "user_id") if login["kind"] == "user" else ("clients", "client_id")
    conn = db.connect()
    me = conn.execute(f"SELECT {key} AS id, full_name, email, password_hash FROM {table} WHERE {key} = ?",
                      (login["id"],)).fetchone()
    error = None
    if request.method == "POST":
        password, again = request.form.get("password", ""), request.form.get("password2", "")
        if not me or not me["password_hash"] or not check_password_hash(me["password_hash"],
                                                                        request.form.get("current", "")):
            error = "The current password is wrong. Nothing was changed."
        elif len(password) < MIN_PASSWORD:
            error = f"The new password must have at least {MIN_PASSWORD} characters."
        elif password != again:
            error = "The two new passwords are not the same."
        elif check_password_hash(me["password_hash"], password):
            error = "The new password is the same as the current one. Choose another one."
        else:
            conn.execute(f"UPDATE {table} SET password_hash = ? WHERE {key} = ?",
                         (generate_password_hash(password), login["id"]))
            conn.close()
            told = me["email"] and tell_password_changed(me["email"], me["full_name"])
            flash(tr("Your password was changed: only the new hash was saved.")
                  + (" " + tr("We sent an e-mail about it to {email}.", email=me['email']) if told else ""), "ok")
            return redirect(url_for("home"))
    conn.close()
    return render_template("password_change.html", error=error, min_password=MIN_PASSWORD,
                           email=me["email"] if me else None), (400 if error else 200)


def unlock(email):
    """After a reset the brute-force lock of this account (features/security.py, Dias) is not needed any more."""
    try:
        from features import security
    except ImportError:
        return
    security.LOCKED.pop(f"email {email}", None)
    security.FAILS.pop(f"email {email}", None)

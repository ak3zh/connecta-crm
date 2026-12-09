"""Accounts by e-mail – Dias (Architecture & Security). From a demo to a real product.

1) Sign up (/signup): a client creates his own account – name, e-mail, phone, password.
   The account can log in only after he CONFIRMS the e-mail: we send a one-time link (24 hours).
2) Invite an employee (/accounts/invite, only the Admin): name, e-mail, role. The employee gets a link
   (72 hours), opens it and chooses his password himself – nobody else ever knows it.
3) Forgot password for clients (/account/forgot): a reset link (30 minutes) to the client's e-mail.
   (Staff use "Forgot password?" of Danil – /login/forgot.)
4) A client can log in with his phone OR his e-mail.
5) Several businesses (Database 2.9): the invitation is for the business chosen at the top. A person who already
   has an account is simply added to this business (same login, he switches at the top) and gets an e-mail.
   On sign up the client chooses the business he buys from.
Like the password, a link is never saved: ACCOUNT_TOKENS keeps only its SHA-256 hash. Every link works ONCE.
The answer of "send again" / "forgot" is always the same, so nobody can find out which e-mails are real.

E-mail: every e-mail goes through features/mail.py (Dias): with SMTP_HOST (+ SMTP_PORT, SMTP_USER, SMTP_PASSWORD,
SMTP_FROM) in .env – e.g. Gmail with an app password – a REAL e-mail is sent; without it the e-mail is saved as a
.eml file in outbox/ (class demo without internet). How to set Gmail: docs/guides/MAIL_SETUP_RU.txt.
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

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db
from features.i18n import translate as tr

try:
    from features import mail                       # one place for every e-mail (Gmail etc.)
except ImportError:
    mail = None

bp = Blueprint("accounts", __name__)
NAV = [("accounts.invite", "Invite")]

OPEN_PAGES = {"accounts.signup", "accounts.confirm", "accounts.resend", "accounts.forgot", "accounts.reset"}
ADMIN_PAGES = {"accounts.invite"}
try:
    from features import access
    access.ALWAYS_OPEN.update(OPEN_PAGES)           # a guest must be able to sign up and confirm
    access.CLIENT_OPEN.update(OPEN_PAGES)
    access.MANAGER_CLOSED.update(ADMIN_PAGES)        # only the Admin invites employees
except ImportError:
    pass

HOURS = {"confirm_client": 24, "confirm_user": 72}  # how long a confirmation link works
RESET_MINUTES = 30
MAX_LINKS, WINDOW_MINUTES = 3, 15                   # at most 3 e-mails per account in 15 minutes
MIN_PASSWORD = 8
ROLES = ("Manager", "Warehouse", "Admin")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^\+7\d{10}$")
TIME = "%Y-%m-%d %H:%M:%S"
OUTBOX = os.path.join(db.ROOT, "outbox")
SAME_ANSWER = "If this e-mail belongs to an account, we sent a link to it. Check your mailbox."
LOGIN_FORMS = {"login.staff_login": ("user", "email"), "warehouse.login": ("user", "email"),
               "login.client_login": ("client", "phone")}


def now():
    return datetime.now()                            # one place, so the tests can move the clock


def stamp(moment):
    return moment.strftime(TIME)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def is_admin():
    login = session.get("login")
    return bool(login and login.get("kind") == "user" and login.get("role") == "Admin")


# ----- e-mail -----

def send_mail(to, name, subject, text, button, link):
    """A real e-mail (SMTP_HOST set) or a .eml file in outbox/. Returns 'smtp' or the file path."""
    message = EmailMessage()
    message["Subject"] = f"Connecta CRM: {subject}"
    message["From"] = os.environ.get("SMTP_FROM", "Connecta CRM <no-reply@connecta.local>")
    message["To"] = to
    message["Date"] = formatdate(localtime=True)
    message.set_content(f"Hello {name},\n\n{text}\n\n{button}:\n{link}\n\n"
                        f"If it was not you, just ignore this e-mail.\n\nConnecta CRM")
    message.add_alternative(
        f"<p>Hello {html.escape(name)},</p><p>{html.escape(text)}</p>"
        f'<p><a href="{html.escape(link)}" style="display:inline-block;padding:10px 18px;background:#2563eb;'
        f'color:#fff;border-radius:8px;text-decoration:none">{html.escape(button)}</a></p>'
        f'<p style="color:#555">If it was not you, just ignore this e-mail.</p><p>Connecta CRM</p>', subtype="html")
    if mail is not None:
        return mail.send(message, outbox=OUTBOX)     # Gmail / any mail server, or outbox/ (features/mail.py)
    host = os.environ.get("SMTP_HOST")
    if host:
        with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", "587")), timeout=10) as smtp:
            if os.environ.get("SMTP_STARTTLS", "1") == "1":
                smtp.starttls()
            if os.environ.get("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
            smtp.send_message(message)
        return "smtp"
    os.makedirs(OUTBOX, exist_ok=True)
    path = os.path.join(OUTBOX, f"{now():%Y-%m-%d_%H-%M-%S}_{re.sub(r'[^A-Za-z0-9@._-]', '_', to)}.eml")
    with open(path, "wb") as f:
        f.write(bytes(message))
    return path


# ----- links (ACCOUNT_TOKENS) -----

def new_link(conn, purpose, kind, account_id, email, lifetime):
    """Save the HASH of a new random link (older links of the same kind stop working) and return the link."""
    token = secrets.token_urlsafe(32)
    created = now()
    conn.execute("UPDATE account_tokens SET used_at = ? WHERE purpose = ? AND kind = ? AND account_id = ? "
                 "AND used_at IS NULL", (stamp(created), purpose, kind, account_id))
    conn.execute("INSERT INTO account_tokens (purpose, kind, account_id, email, token_hash, created_at, expires_at) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?)",
                 (purpose, kind, account_id, email, hash_token(token), stamp(created), stamp(created + lifetime)))
    endpoint = "accounts.confirm" if purpose == "confirm" else "accounts.reset"
    return page_link(endpoint, token=token)


def page_link(endpoint, **values):
    """A full link for an e-mail (SITE_URL from .env wins, see features/mail.py)."""
    if mail is not None:
        return mail.link(endpoint, **values)
    return url_for(endpoint, _external=True, **values)


def too_many(conn, kind, account_id):
    since = stamp(now() - timedelta(minutes=WINDOW_MINUTES))
    return conn.execute("SELECT COUNT(*) FROM account_tokens WHERE kind = ? AND account_id = ? AND created_at > ?",
                        (kind, account_id, since)).fetchone()[0] >= MAX_LINKS


def find_token(conn, token, purpose):
    """The token row and why it cannot be used (None = it can be used)."""
    row = conn.execute("SELECT * FROM account_tokens WHERE token_hash = ? AND purpose = ?",
                       (hash_token(token), purpose)).fetchone() if token else None
    if row is None:
        return None, "This link is wrong. Copy the whole link from the e-mail, or ask for a new one."
    if row["used_at"] is not None:
        return row, "This link was already used, or a newer link was sent."
    if str(row["expires_at"]) <= stamp(now()):
        return row, "This link is too old and does not work any more. Ask for a new one."
    return row, None


def account(conn, kind, account_id):
    table, key = ("users", "user_id") if kind == "user" else ("clients", "client_id")
    return conn.execute(f"SELECT {key} AS id, full_name, email, email_confirmed_at, password_hash "
                        f"FROM {table} WHERE {key} = ?", (account_id,)).fetchone()


def by_email(conn, email):
    """(kind, row) of the account with this e-mail: a client first, then staff. (None, None) if none."""
    for kind, table, key in (("client", "clients", "client_id"), ("user", "users", "user_id")):
        row = conn.execute(f"SELECT {key} AS id, full_name, email, email_confirmed_at FROM {table} "
                           f"WHERE lower(email) = ?", (email,)).fetchone()
        if row:
            return kind, row
    return None, None


def mail_or_rollback(conn, send):
    """Send the e-mail inside the open transaction: no e-mail -> ROLLBACK (no link that nobody got)."""
    try:
        send()
        conn.execute("COMMIT")
        return True
    except (OSError, smtplib.SMTPException) as e:
        conn.execute("ROLLBACK")
        current_app.logger.warning("E-mail not sent: %s", e)
        flash("The e-mail could not be sent (the mail server did not answer). Try again later.", "error")
        return False


def check_password(password, again):
    if len(password) < MIN_PASSWORD:
        return f"The password must have at least {MIN_PASSWORD} characters."
    if password != again:
        return "The two passwords are not the same."
    return None


@bp.app_context_processor
def links():
    """login.html shows "Create an account" and the client "Forgot password?" only when this file is there."""
    return {"signup_link": url_for("accounts.signup"), "client_forgot_link": url_for("accounts.forgot")}


# ----- the rules before a page opens -----

@bp.before_app_request
def rules():
    if request.endpoint in ADMIN_PAGES and not is_admin():
        abort(403)
    if request.method == "POST" and request.endpoint in LOGIN_FORMS:
        return not_confirmed(*LOGIN_FORMS[request.endpoint])
    return None


def not_confirmed(kind, field):
    """A RIGHT password, but the e-mail of a new account is not confirmed yet -> no login.
    (Sample accounts and accounts made before were made by the Admin: they have no confirmation link.)"""
    value = request.form.get(field, "").strip()
    if not value:
        return None
    conn = db.connect()
    if kind == "user":
        row = conn.execute("SELECT user_id AS id, email, email_confirmed_at, password_hash FROM users "
                           "WHERE lower(email) = ? OR phone = ?", (value.lower(), value.replace(" ", ""))).fetchone()
    else:
        row = conn.execute("SELECT client_id AS id, email, email_confirmed_at, password_hash FROM clients "
                           "WHERE phone = ? OR lower(email) = ?", (value.replace(" ", ""), value.lower())).fetchone()
    waiting = row is not None and row["email_confirmed_at"] is None and conn.execute(
        "SELECT COUNT(*) FROM account_tokens WHERE purpose = 'confirm' AND kind = ? AND account_id = ?",
        (kind, row["id"])).fetchone()[0] > 0
    conn.close()
    password = request.form.get("password", "")
    if waiting and row["password_hash"] and check_password_hash(row["password_hash"], password):
        flash(f"Confirm your e-mail first: open the link we sent to {row['email']}. "
              f"No e-mail? Send it again below.", "error")
        return redirect(url_for("accounts.resend", email=row["email"]))
    return None


# ----- 1) sign up of a client -----

@bp.route("/signup", methods=["GET", "POST"])
def signup():
    form, error = request.form, None
    if request.method == "POST":
        name, email = form.get("full_name", "").strip(), form.get("email", "").strip().lower()
        phone = form.get("phone", "").replace(" ", "").strip()
        company = form.get("company_name", "").strip() or None
        error = (("Write your name." if not name else None)
                 or (None if EMAIL.match(email) else "The e-mail must look like name@domain.kz.")
                 or (None if PHONE.match(phone) else "The phone must look like +77010000001 (+7 and 10 digits).")
                 or check_password(form.get("password", ""), form.get("password2", "")))
        if not error:
            conn = db.connect()
            business = chosen_business(conn, form.get("business_id"))
            # the manager (of this business) with the fewest clients gets the new client
            manager = conn.execute("SELECT u.user_id FROM users u JOIN business_members m ON m.user_id = u.user_id "
                                   "LEFT JOIN clients c ON c.assigned_user_id = u.user_id AND c.business_id = m.business_id "
                                   "WHERE m.business_id = ? AND m.role IN ('Manager', 'Admin') GROUP BY u.user_id, m.role "
                                   "ORDER BY m.role = 'Admin', COUNT(c.client_id), u.user_id LIMIT 1",
                                   (business,)).fetchone()
            conn.execute("BEGIN")
            try:
                client_id = conn.execute("SELECT COALESCE(MAX(client_id), 100) + 1 FROM clients").fetchone()[0]
                conn.execute("INSERT INTO clients (client_id, full_name, phone, company_name, assigned_user_id, created_at, "
                             "password_hash, email, business_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                             (client_id, name, phone, company, manager[0] if manager else 1, now().date().isoformat(),
                              generate_password_hash(form.get("password", "")), email, business))
                link = new_link(conn, "confirm", "client", client_id, email, timedelta(hours=HOURS["confirm_client"]))
            except sqlite3.IntegrityError as e:
                conn.execute("ROLLBACK")
                conn.close()
                text = str(e)
                error = ("An account with this e-mail already exists. Log in or use Forgot password."
                         if "email" in text else "An account with this phone already exists. Log in or ask your manager."
                         if "phone" in text else f"The database did not accept it: {text}")
                return render_template("signup.html", form=form, error=error, businesses=all_businesses()), 400
            sent = mail_or_rollback(conn, lambda: send_mail(
                email, name, "confirm your e-mail", "Thank you for signing up. Please confirm that this e-mail is yours.",
                "Confirm my e-mail", link))
            conn.close()
            if sent:
                flash(f"Account created. We sent a link to {email}: open it to confirm the e-mail, then log in. "
                      f"The link works {HOURS['confirm_client']} hours.", "ok")
                return redirect(url_for("login.login_page"))
            return redirect(url_for("accounts.signup"))
    return render_template("signup.html", form=form, error=error, businesses=all_businesses()), (400 if error else 200)


def all_businesses():
    conn = db.connect()
    try:
        return conn.execute("SELECT business_id, name FROM businesses ORDER BY business_id").fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def chosen_business(conn, value):
    """The business a new client buys from: the one he chose, if it exists; else business 1."""
    try:
        row = conn.execute("SELECT business_id FROM businesses WHERE business_id = ?", (int(value or 1),)).fetchone()
    except (ValueError, sqlite3.Error):
        row = None
    return row[0] if row else 1


# ----- 2) invitation of an employee (Admin) -----

@bp.route("/accounts/invite", methods=["GET", "POST"])
def invite():
    form, error = request.form, None
    conn = db.connect()
    if request.method == "POST":
        name, email, role = form.get("full_name", "").strip(), form.get("email", "").strip().lower(), form.get("role")
        error = (("Write the name." if not name else None)
                 or (None if EMAIL.match(email) else "The e-mail must look like name@domain.kz.")
                 or (None if role in ROLES else "Choose the role."))
        existing = conn.execute("SELECT user_id, full_name FROM users WHERE lower(email) = ?", (email,)).fetchone() \
            if not error else None
        if existing is not None:
            # Database 2.9: the person already has an account -> only a new row in BUSINESS_MEMBERS
            error = add_to_business(conn, existing, email, role)
            if not error:
                conn.close()
                return redirect(url_for("accounts.invite"))
        if not error:
            conn.execute("BEGIN")
            try:
                user_id = conn.execute("SELECT COALESCE(MAX(user_id), 0) + 1 FROM users").fetchone()[0]
                # a random password nobody knows: the employee chooses his own one with the link
                conn.execute("INSERT INTO users (user_id, full_name, email, role, password_hash) VALUES (?, ?, ?, ?, ?)",
                             (user_id, name, email, role, generate_password_hash(secrets.token_urlsafe(32))))
                if has_businesses(conn):          # he works in the business chosen at the top
                    conn.execute("INSERT INTO business_members (business_id, user_id, role) VALUES (?, ?, ?)",
                                 (db.business_id(), user_id, role))
                link = new_link(conn, "confirm", "user", user_id, email, timedelta(hours=HOURS["confirm_user"]))
            except sqlite3.IntegrityError as e:
                conn.execute("ROLLBACK")
                error = "An employee with this e-mail already exists." if "email" in str(e) else str(e)
            else:
                if mail_or_rollback(conn, lambda: send_mail(
                        email, name, "you are invited", f"You are invited to Connecta CRM as {role}. "
                        f"Open the link to confirm your e-mail and choose your password.", "Choose my password", link)):
                    flash(tr("Invitation sent to {email} ({role}). The link works {hours} hours.", email=email,
                             role=tr(role), hours=HOURS['confirm_user']), "ok")
                    conn.close()
                    return redirect(url_for("accounts.invite"))
    in_business = ("AND u.user_id IN (SELECT user_id FROM business_members WHERE business_id = ?) "
                   if has_businesses(conn) else "AND ? IS NOT NULL ")
    waiting = conn.execute(
        "SELECT u.user_id, u.full_name, u.email, u.role, u.email_confirmed_at, MAX(t.created_at) AS sent "
        "FROM users u JOIN account_tokens t ON t.kind = 'user' AND t.account_id = u.user_id AND t.purpose = 'confirm' "
        "WHERE 1 = 1 " + in_business +
        "GROUP BY u.user_id, u.full_name, u.email, u.role, u.email_confirmed_at ORDER BY sent DESC",
        (db.business_id(),)).fetchall()
    conn.close()
    return render_template("invite.html", form=form, error=error, roles=ROLES, invited=waiting,
                           hours=HOURS["confirm_user"]), (400 if error else 200)


def has_businesses(conn):
    try:
        conn.execute("SELECT 1 FROM business_members LIMIT 1")
        return True
    except sqlite3.Error:
        return False


def add_to_business(conn, user, email, role):
    """An employee who already has an account: add him to the chosen business and tell him by e-mail.
    Returns an error text, or None (then a green message is already shown)."""
    if not has_businesses(conn):
        return "An employee with this e-mail already exists."
    business = conn.execute("SELECT name FROM businesses WHERE business_id = ?", (db.business_id(),)).fetchone()
    try:
        conn.execute("INSERT INTO business_members (business_id, user_id, role) VALUES (?, ?, ?)",
                     (db.business_id(), user["user_id"], role))
    except sqlite3.IntegrityError:
        return "This person already works in this business."
    name = business["name"] if business else "a new business"
    try:
        send_mail(email, user["full_name"], f"you now work in {name}",
                  f"You were added to {name} in Connecta CRM as {role}. Log in with your usual e-mail or phone and "
                  f"password, then choose {name} in the business switcher at the top of the page.",
                  "Open Connecta CRM", page_link("login.login_page"))
        mailed = " and got an e-mail about it"
    except (OSError, smtplib.SMTPException) as e:
        current_app.logger.warning("E-mail not sent: %s", e)
        mailed = " (the e-mail could not be sent, tell him yourself)"
    flash(f"{user['full_name']} already has an account: added to {name} as {role}{mailed}. "
          f"He uses the same login and switches at the top.", "ok")
    return None


# ----- confirm the e-mail (both) -----

@bp.route("/account/confirm", methods=["GET", "POST"])
def confirm():
    token = request.values.get("token", "")
    conn = db.connect()
    row, problem = find_token(conn, token, "confirm")
    if problem:
        conn.close()
        return render_template("account_link.html", problem=problem, mode="confirm"), 400
    who = account(conn, row["kind"], row["account_id"])
    table, key = ("users", "user_id") if row["kind"] == "user" else ("clients", "client_id")
    choose_password = row["kind"] == "user"          # an invited employee has no password yet
    error = None
    if request.method == "POST" or not choose_password:
        if choose_password:
            error = check_password(request.form.get("password", ""), request.form.get("password2", ""))
        if not error:
            conn.execute("BEGIN")                     # confirmed + (new password) + link used: together
            conn.execute(f"UPDATE {table} SET email_confirmed_at = ? WHERE {key} = ?", (stamp(now()), row["account_id"]))
            if choose_password:
                conn.execute(f"UPDATE {table} SET password_hash = ? WHERE {key} = ?",
                             (generate_password_hash(request.form["password"]), row["account_id"]))
            conn.execute("UPDATE account_tokens SET used_at = ? WHERE token_id = ?", (stamp(now()), row["token_id"]))
            conn.execute("COMMIT")
            conn.close()
            flash(f"E-mail {who['email']} confirmed. You can log in now.", "ok")
            return redirect(url_for("login.login_page"))
    conn.close()
    return render_template("account_link.html", problem=None, mode="choose", token=token, email=who["email"],
                           error=error, min_password=MIN_PASSWORD), (400 if error else 200)


@bp.route("/account/resend", methods=["GET", "POST"])
def resend():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        conn = db.connect()
        kind, row = by_email(conn, email)
        if row is not None and row["email_confirmed_at"] is None and not too_many(conn, kind, row["id"]):
            conn.execute("BEGIN")
            link = new_link(conn, "confirm", kind, row["id"], row["email"],
                            timedelta(hours=HOURS["confirm_client" if kind == "client" else "confirm_user"]))
            if not mail_or_rollback(conn, lambda: send_mail(row["email"], row["full_name"], "confirm your e-mail",
                                                            "Please confirm that this e-mail is yours.",
                                                            "Confirm my e-mail", link)):
                conn.close()
                return redirect(url_for("accounts.resend"))
        conn.close()
        flash(SAME_ANSWER, "ok")
        return redirect(url_for("accounts.resend"))
    return render_template("account_email.html", mode="resend", email=request.args.get("email", ""))


# ----- 3) forgot password of a client -----

@bp.route("/account/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        conn = db.connect()
        row = conn.execute("SELECT client_id AS id, full_name, email FROM clients WHERE lower(email) = ? "
                           "AND deleted_at IS NULL", (email,)).fetchone()
        if row is not None and not too_many(conn, "client", row["id"]):
            conn.execute("BEGIN")
            link = new_link(conn, "reset", "client", row["id"], row["email"], timedelta(minutes=RESET_MINUTES))
            if not mail_or_rollback(conn, lambda: send_mail(
                    row["email"], row["full_name"], "reset your password",
                    f"Somebody asked to reset the password of your account. The link works {RESET_MINUTES} minutes.",
                    "Choose a new password", link)):
                conn.close()
                return redirect(url_for("accounts.forgot"))
        conn.close()
        flash(SAME_ANSWER, "ok")
        return redirect(url_for("accounts.forgot"))
    return render_template("account_email.html", mode="forgot", email="", minutes=RESET_MINUTES)


@bp.route("/account/reset", methods=["GET", "POST"])
def reset():
    token = request.values.get("token", "")
    conn = db.connect()
    row, problem = find_token(conn, token, "reset")
    if problem:
        conn.close()
        return render_template("account_link.html", problem=problem, mode="reset"), 400
    error = None
    if request.method == "POST":
        error = check_password(request.form.get("password", ""), request.form.get("password2", ""))
        if not error:
            conn.execute("BEGIN")
            conn.execute("UPDATE clients SET password_hash = ?, email_confirmed_at = COALESCE(email_confirmed_at, ?) "
                         "WHERE client_id = ?", (generate_password_hash(request.form["password"]), stamp(now()),
                                                 row["account_id"]))
            conn.execute("UPDATE account_tokens SET used_at = ? WHERE token_id = ?", (stamp(now()), row["token_id"]))
            conn.execute("COMMIT")
            conn.close()
            flash("Password changed (only its hash was saved). You can log in now.", "ok")
            return redirect(url_for("login.login_page"))
    conn.close()
    return render_template("account_link.html", problem=None, mode="reset_form", token=token, email=row["email"],
                           error=error, min_password=MIN_PASSWORD), (400 if error else 200)

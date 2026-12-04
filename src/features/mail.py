"""Real e-mails – Dias (Architecture & Security). One place that sends every e-mail of the CRM.

Who uses it: e-mail confirmation, invitations and client password reset (features/accounts.py, Dias),
staff password reset and "password changed" (features/password_reset.py, Danil), and the order
notifications to clients below.

How an e-mail goes out:
  - .env has SMTP_HOST (+ SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM) -> a REAL e-mail through that server.
    Gmail: SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USER=your address, SMTP_PASSWORD=the 16-letter
    "app password" (Google account -> Security -> App passwords; spaces are removed automatically).
    Port 465 uses SSL from the start, any other port uses STARTTLS (the connection is encrypted before the login).
  - no SMTP_HOST (class demo, no internet) -> the e-mail is saved as a .eml file in outbox/ (double-click opens it).
  - the sample accounts (…@example.kz) are not real mailboxes: their e-mails ALWAYS go to outbox/, even with
    Gmail set, so the CRM never writes to a stranger. Use your own e-mail (Sign up / Invite) to get a real one.
The password of the mailbox is only in .env (not in git, not on any page): the page shows it as ••••.

Pages (only the owner of the system):
  /mail          is the mail server set? From whom? Send a TEST e-mail to any address; the last 20 e-mails.
Command line (no browser needed):
  cd src && ../.venv/bin/python -m features.mail you@gmail.com      -> sends a test e-mail and prints what happened.

Order notifications: when an order of a client is created or its status changes (Paid, Delivered, Cancelled),
the client gets an e-mail – only if he has a CONFIRMED e-mail. Turn it off with NOTIFY_CLIENTS=0 in .env.
"""
import html
import os
import re
import smtplib
import ssl
import sys
import threading
from collections import deque
from datetime import datetime
from email.message import EmailMessage
from email.utils import formataddr, formatdate, parseaddr

from flask import Blueprint, abort, flash, has_request_context, redirect, render_template, request, session, url_for

import db

bp = Blueprint("mail", __name__)
NAV = [("mail.page", "Mail")]

OUTBOX = os.path.join(db.ROOT, "outbox")              # outbox/ is in the project folder, next to src/
TIMEOUT = 15
# Not real mailboxes: e-mails to them stay in outbox/ even when a real mail server is set
DEMO_DOMAINS = ("example.kz", "example.com", "example.org", "example.net", "connecta.local")
DEMO_ENDINGS = (".test", ".local", ".invalid", ".example", ".localhost")
# A real address: Latin letters only (a mail server closes the connection on "твоя.почта@gmail.com")
ADDRESS = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
RECENT = deque(maxlen=20)        # the last e-mails (kept in memory: the page shows them to the owner)

try:
    from features import access
    access.SYSTEM_PAGES.update({"mail.page", "mail.test"})     # the owner of the system only
except (ImportError, AttributeError):
    pass


# ---------- settings ----------

def settings():
    """The mail settings from .env (read every time, so a change of .env works after a restart)."""
    port = int(os.environ.get("SMTP_PORT") or 587)
    user = os.environ.get("SMTP_USER", "").strip()
    return {"host": os.environ.get("SMTP_HOST", "").strip(), "port": port, "user": user,
            "password": re.sub(r"\s+", "", os.environ.get("SMTP_PASSWORD", "")),   # Gmail shows "abcd efgh ijkl mnop"
            "sender": sender_line(os.environ.get("SMTP_FROM", ""), user),
            "ssl": port == 465, "starttls": port != 465 and os.environ.get("SMTP_STARTTLS", "1") == "1",
            "site": os.environ.get("SITE_URL", "").strip().rstrip("/"),
            "notify": os.environ.get("NOTIFY_CLIENTS", "1") != "0"}


def sender_line(raw, user):
    """'Connecta CRM <x@gmail.com>' from SMTP_FROM – also when it was written without < > :
    'Connecta CRM x@gmail.com' would be ONE address with spaces, and Gmail closes the connection on it."""
    raw = (raw or "").strip()
    name, address = parseaddr(raw)
    if not ADDRESS.match(address or ""):
        found = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}", raw)
        address = found.group(0) if found else ""
        name = raw.replace(address, "").strip(' <>"') if found else raw
    address = address or user or "no-reply@connecta.local"
    return formataddr((name or "Connecta CRM", address))


def configured():
    return bool(settings()["host"])


def is_demo_address(address):
    domain = parseaddr(address or "")[1].rpartition("@")[2].lower()
    return not domain or domain in DEMO_DOMAINS or domain.endswith(DEMO_ENDINGS)


def link(endpoint, **values):
    """A full link for an e-mail. SITE_URL in .env (e.g. the address of the server) wins over the address
    of the browser, so a link works from a phone too when the CRM runs on a real server."""
    site = settings()["site"]
    if site and has_request_context():
        return site + url_for(endpoint, **values)
    if has_request_context():
        return url_for(endpoint, _external=True, **values)
    return (site or "http://127.0.0.1:5000") + "/"


def valid_address(address):
    return bool(ADDRESS.match(address or ""))


def tls_context():
    """Encryption WITH a check of the server certificate: the password goes only to the real smtp.gmail.com.
    Python from python.org on a Mac has no list of certificates of its own -> take the list of macOS."""
    context = ssl.create_default_context()
    paths = ssl.get_default_verify_paths()
    if not (paths.cafile or paths.capath) and os.path.exists("/etc/ssl/cert.pem"):
        context.load_verify_locations("/etc/ssl/cert.pem")
    return context


def explain(error):
    """A clear sentence for the owner instead of a technical error."""
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return ("The mail server did not accept the login. For Gmail use the 16-letter APP password "
                "(Google account → Security → 2-Step Verification → App passwords), not the normal password, "
                "and check SMTP_USER.")
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "The mail server refused this address. Write a real e-mail in Latin letters, e.g. name@gmail.com."
    if isinstance(error, smtplib.SMTPSenderRefused):
        return "The mail server refused the sender: SMTP_FROM must be the same address as SMTP_USER (Gmail)."
    if isinstance(error, smtplib.SMTPServerDisconnected):
        return ("The mail server closed the connection. Usually: the address of the recipient is not real "
                "(write it in Latin letters, e.g. name@gmail.com), or SMTP_USER / SMTP_PASSWORD in .env are wrong. "
                "Check both and try again.")
    if isinstance(error, ssl.SSLCertVerificationError):
        return ("The certificate of the mail server could not be checked, so the password was NOT sent. "
                "Python on a Mac: run 'Install Certificates.command' in Applications → Python 3.x.")
    if isinstance(error, (TimeoutError, ConnectionError, OSError)) and not isinstance(error, smtplib.SMTPException):
        return f"No connection to {settings()['host']}:{settings()['port']}. Check the internet, SMTP_HOST and SMTP_PORT."
    return f"The mail server said: {error}"


def remember(to, subject, how, problem=None):
    RECENT.appendleft({"when": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "to": to, "subject": subject,
                       "how": how, "problem": problem})


# ---------- sending ----------

def send(message, outbox=None):
    """Send one EmailMessage. Returns 'smtp' (a real e-mail) or the path of the .eml file in outbox/.
    A problem of the mail server raises the error (the caller decides: ROLLBACK, a red message ...)."""
    s = settings()
    to = message["To"]
    del message["From"]
    message["From"] = s["sender"]                    # Gmail sends only "from" the logged-in address
    if not message["Date"]:
        message["Date"] = formatdate(localtime=True)
    if s["host"] and not is_demo_address(to):
        try:
            if not valid_address(parseaddr(to)[1]):
                raise smtplib.SMTPRecipientsRefused({to: (553, b"not a real e-mail address")})
            if s["ssl"]:
                server = smtplib.SMTP_SSL(s["host"], s["port"], timeout=TIMEOUT, context=tls_context())
            else:
                server = smtplib.SMTP(s["host"], s["port"], timeout=TIMEOUT)
            with server as smtp:
                if s["starttls"]:
                    smtp.starttls(context=tls_context())   # encrypt (and check the server) BEFORE the password
                if s["user"]:
                    smtp.login(s["user"], s["password"])
                # the "envelope" sender = the logged-in Gmail address (Gmail refuses any other)
                smtp.send_message(message, from_addr=s["user"] or parseaddr(s["sender"])[1])
        except (OSError, smtplib.SMTPException) as error:
            remember(to, message["Subject"], "error", explain(error))
            raise
        remember(to, message["Subject"], "smtp")
        return "smtp"
    folder = outbox or OUTBOX
    os.makedirs(folder, exist_ok=True)
    safe_to = re.sub(r"[^A-Za-z0-9@._-]", "_", to or "nobody")
    path = os.path.join(folder, f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}_{safe_to}.eml")
    with open(path, "wb") as f:
        f.write(bytes(message))
    remember(to, message["Subject"], "outbox",
             "sample address – kept in outbox/" if s["host"] else "no mail server in .env – kept in outbox/")
    return path


def build(to, name, subject, text, button=None, url=None, lines=None):
    """A simple e-mail: plain text + the same as HTML with a blue button."""
    message = EmailMessage()
    message["Subject"] = f"Connecta CRM: {subject}"
    message["To"] = to
    message["Date"] = formatdate(localtime=True)
    plain = f"Hello {name},\n\n{text}\n"
    if lines:
        plain += "\n" + "\n".join(lines) + "\n"
    if button and url:
        plain += f"\n{button}:\n{url}\n"
    message.set_content(plain + "\nConnecta CRM")
    body = f"<p>Hello {html.escape(name)},</p><p>{html.escape(text)}</p>"
    if lines:
        body += "<ul>" + "".join(f"<li>{html.escape(line)}</li>" for line in lines) + "</ul>"
    if button and url:
        body += (f'<p><a href="{html.escape(url)}" style="display:inline-block;padding:10px 18px;background:#2563eb;'
                 f'color:#fff;border-radius:8px;text-decoration:none">{html.escape(button)}</a></p>')
    message.add_alternative(body + "<p>Connecta CRM</p>", subtype="html")
    return message


# ---------- order notifications to clients ----------

STATUS_TEXT = {"New": "We received your order.", "Paid": "Your payment was received.",
               "Delivered": "Your order was delivered. Thank you!", "Cancelled": "Your order was cancelled."}


def notify_client(order_id, old_status, new_status):
    """Called by db.py after an order is saved (db.ORDER_LISTENERS). Never breaks the order itself."""
    if not settings()["notify"]:
        return
    conn = db.connect()
    try:
        order = conn.execute(
            "SELECT o.order_id, o.order_date, o.delivery_date, o.total_amount, c.full_name, c.email, "
            "c.email_confirmed_at, b.name AS business FROM orders o JOIN clients c ON c.client_id = o.client_id "
            "LEFT JOIN businesses b ON b.business_id = c.business_id WHERE o.order_id = ?", (order_id,)).fetchone()
        if order is None or not order["email"] or not order["email_confirmed_at"]:
            return
        items = conn.execute("SELECT p.product_name, oi.quantity, oi.unit_price FROM order_items oi "
                             "JOIN products p ON p.product_id = oi.product_id WHERE oi.order_id = ?",
                             (order_id,)).fetchall()
    finally:
        conn.close()
    lines = [f"{i['product_name']} × {i['quantity']} = {i['quantity'] * i['unit_price']:,.0f} ₸" for i in items]
    lines.append(f"Total: {order['total_amount']:,.0f} ₸ · delivery {order['delivery_date']}")
    shop = order["business"] or "Connecta CRM"
    message = build(order["email"], order["full_name"], f"order {order_id} – {new_status}",
                    f"{STATUS_TEXT.get(new_status, 'The status of your order changed.')} "
                    f"Order {order_id} from {shop} is now {new_status}.", "Open my account",
                    link("client.dashboard") if has_request_context() else None, lines)
    if settings()["host"] and not is_demo_address(order["email"]) and os.environ.get("MAIL_BACKGROUND", "1") != "0":
        threading.Thread(target=quiet_send, args=(message,), daemon=True).start()   # the page does not wait
    # MAIL_BACKGROUND=0 (PythonAnywhere: no threads in a web app): sent right away, the page waits ~1 second
    else:
        quiet_send(message)


def quiet_send(message):
    try:
        send(message)
    except (OSError, smtplib.SMTPException):
        pass                                         # already in RECENT with the reason; the order is saved


db.ORDER_LISTENERS.append(notify_client)


# ---------- the page of the owner ----------

def owner_only():
    login = session.get("login") or {}
    if login and not (login.get("kind") == "user" and login.get("system_admin", login.get("role") == "Admin")):
        abort(403)


@bp.route("/mail")
def page():
    owner_only()
    s = settings()
    shown = {**s, "password": "••••" if s["password"] else "(empty)"}
    return render_template("mail.html", s=shown, configured=configured(), recent=list(RECENT),
                           demo_domains=DEMO_DOMAINS, outbox=OUTBOX)


@bp.route("/mail/test", methods=["POST"])
def test():
    owner_only()
    to = request.form.get("to", "").strip()
    if not valid_address(to):
        flash("Write a real e-mail address for the test, in Latin letters, e.g. name@gmail.com.", "error")
        return redirect(url_for("mail.page"))
    message = build(to, "friend", "test e-mail", "This is a test e-mail from Connecta CRM. If you can read it, "
                    "the mail server works and the CRM can send confirmation links, password resets and order news.")
    try:
        how = send(message)
    except (OSError, smtplib.SMTPException) as error:
        flash(f"The test e-mail was NOT sent. {explain(error)}", "error")
        return redirect(url_for("mail.page"))
    if how == "smtp":
        flash(f"Test e-mail sent to {to} through {settings()['host']}. Check the mailbox (and the Spam folder).", "ok")
    else:
        flash(f"Not sent through a mail server: {'this is a sample address' if configured() else 'SMTP_HOST is not set in .env'}. "
              f"The e-mail was saved in outbox/.", "error")
    return redirect(url_for("mail.page"))


def diagnose(to, out=print):
    """Step by step, like send(), but says WHICH step fails. Never prints the password (only facts about it)."""
    s = settings()
    password = s["password"]
    out(f"Mail server: {s['host'] or '-'}:{s['port']}, user {s['user'] or '-'}, from {s['sender']}")
    out(f"Password in .env: {len(password)} characters (a Gmail app password has 16), "
        f"only Latin letters and digits: {'yes' if password.isascii() and password.isalnum() else 'NO'}")
    if "gmail" in s["host"] and len(password) != 16:
        out("WARNING: this is NOT a Gmail app password (it has exactly 16 letters). Get one: "
            "https://myaccount.google.com/apppasswords – and put it into SMTP_PASSWORD.")
    if not s["host"]:
        out("SMTP_HOST is empty: the e-mail goes to outbox/ (no real sending).")
        return False
    steps = []
    try:
        steps.append("1) connect")
        smtp = (smtplib.SMTP_SSL(s["host"], s["port"], timeout=TIMEOUT, context=tls_context()) if s["ssl"]
                else smtplib.SMTP(s["host"], s["port"], timeout=TIMEOUT))
        out("1) connect ............ ok")
        with smtp:
            if s["starttls"]:
                steps.append("2) encryption (STARTTLS)")
                smtp.starttls(context=tls_context())
                out("2) encryption ......... ok (certificate of the server checked)")
            steps.append("3) login")
            smtp.login(s["user"], password)
            out("3) login .............. ok (the app password is right)")
            steps.append("4) sending")
            smtp.send_message(build(to, "friend", "test e-mail", "This is a test e-mail from Connecta CRM."),
                              from_addr=s["user"])
            out("4) sending ............ ok")
    except (OSError, smtplib.SMTPException, UnicodeError) as error:
        detail = getattr(error, "smtp_code", None)
        out(f"FAILED at step {steps[-1] if steps else '?'}: {type(error).__name__}"
            + (f" {detail} {error.smtp_error.decode(errors='replace')}" if detail else f" {error}"))
        if steps and steps[-1] == "3) login" and isinstance(error, smtplib.SMTPServerDisconnected):
            out("What to do: Gmail did not accept the login. Put the 16-letter APP password into SMTP_PASSWORD "
                "(https://myaccount.google.com/apppasswords), not the normal Gmail password.")
            return False
        out("What to do: " + explain(error) if not isinstance(error, UnicodeError)
            else "What to do: the password has a non-Latin letter – type the app password again (English keyboard).")
        return False
    out(f"Sent to {to}. Check the mailbox (and the Spam folder).")
    return True


if __name__ == "__main__":                           # cd src && ../.venv/bin/python -m features.mail you@gmail.com
    if len(sys.argv) != 2:
        print("Usage: cd src && ../.venv/bin/python -m features.mail you@gmail.com")
        sys.exit(2)
    if not valid_address(sys.argv[1]):
        print(f"'{sys.argv[1]}' is not a real e-mail address. Write YOUR address in Latin letters, "
              "e.g.: cd src && ../.venv/bin/python -m features.mail name@gmail.com")
        sys.exit(2)
    sys.exit(0 if diagnose(sys.argv[1]) else 1)

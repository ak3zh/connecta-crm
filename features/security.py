"""Security – Dias (Architecture & Security).

1) Only the Admin may see and filter the audit log (/audit) and the ban report (/audit/bans).
   Before, a guest (demo mode, not logged in) could open the audit too. Now even a guest gets 403.
2) Ban report (/audit/bans): WHO was banned, WHEN, WHY – "21 requests in 8.4 seconds (limit 20 in 10)",
   or "5 wrong passwords in 40 seconds" – until when, how many more tries were blocked during the ban,
   and an "Unlock now" button. Every ban is written to AUDIT_LOG as its own row (BAN ... / LOCK ...),
   so the report is still there after the server restarts.
3) Brute-force protection: 5 wrong passwords for the same account (email or phone) within 5 minutes
   -> logins for this account are LOCKED for 5 minutes. During the lock even the right password is not
   checked. Works for all three login forms (staff, client, warehouse). It counts also e-mails that do
   not exist, so an attacker cannot find out which accounts are real.

This file only ADDS rules. The old rules (features/access.py: who sees what, the request ban) are not changed.
"""
import re
import time
from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

import db
from features import access

bp = Blueprint("security", __name__)
NAV = [("security.bans", "Bans")]

ADMIN_ONLY = {"access.audit", "security.bans", "security.unlock"}
access.MANAGER_CLOSED.update(ADMIN_ONLY)            # the old rules close these pages for managers too

# Brute force: login form -> the field that names the account
LOGIN_FORMS = {"login.staff_login": "email", "login.client_login": "phone", "warehouse.login": "email"}
MAX_FAILS, FAIL_WINDOW, LOCK_SECONDS = 5, 300, 300  # 5 wrong passwords in 5 minutes -> locked for 5 minutes
WARN_FROM = 3                                       # from the 3rd wrong password: "2 tries left"
FAILS = {}      # account -> times of the last wrong passwords
LOCKED = {}     # account -> time when the lock ends
REPORTED = set()   # request bans of access.py that are already written to the audit: (client_id, ban end)

TIME = "%Y-%m-%d %H:%M:%S"


def now():
    return time.time()                              # one place, so the tests can move the clock


def stamp(t):
    return datetime.fromtimestamp(t).strftime(TIME)


def duration(seconds):
    """130 -> '2 min 10 s', 300 -> '5 min', 6 -> '6 s'"""
    seconds = max(0, round(seconds))
    if seconds < 60:
        return f"{seconds} s"
    return f"{seconds // 60} min" + (f" {seconds % 60} s" if seconds % 60 else "")


def is_admin():
    login = session.get("login")
    return login is not None and login["role"] == "Admin"


def account_of(endpoint):
    """'email dana@example.kz' or 'phone +77010000001' – the account somebody tries to log in to."""
    field = LOGIN_FORMS[endpoint]
    value = request.form.get(field, "").strip()
    value = value.lower() if field == "email" else value.replace(" ", "")
    return f"{field} {value}" if value else None


def blocked(code, title, reason):
    return render_template("security_blocked.html", code=code, title=title, reason=reason), code


def write_event(action, result, category, detail, http_status=429, by_system=True):
    """One row in AUDIT_LOG for a ban, a lock or an unlock (the normal audit of access.py stays as it is).
    A ban is made by the SYSTEM, not by a person: actor = Guest (no id); WHO was banned is in the action,
    e.g. 'BAN client 103' or 'LOCK login email dana@example.kz'. An unlock is made by the Admin."""
    login = {"role": "Guest", "id": None} if by_system else session.get("login")
    conn = db.connect()
    conn.execute("INSERT INTO audit_log (created_at, actor_role, actor_id, action, result, category, http_status, detail) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                 (stamp(now()), login["role"], login["id"], action, result, category, http_status, detail[:300]))
    conn.close()


@bp.before_app_request
def guard():
    g.login_before = session.get("login")
    endpoint = request.endpoint
    if endpoint in ADMIN_ONLY and not is_admin():
        return blocked(403, "Access denied (403)", "Only the Admin (owner) can see and filter the audit log "
                       "and the ban report. Log in as the owner first.")
    if request.method == "POST" and endpoint in LOGIN_FORMS:
        account = account_of(endpoint)
        if account in LOCKED and LOCKED[account] <= now():
            LOCKED.pop(account)                     # the lock is over
        if account and LOCKED.get(account, 0) > now():
            return blocked(429, "Login locked (429)",
                           f"Login locked for {account}: {MAX_FAILS} wrong passwords. Try again in "
                           f"{duration(LOCKED[account] - now())}. The password was NOT checked.")
    return None


@bp.after_app_request
def watch(response):
    if request.method == "POST" and request.endpoint in LOGIN_FORMS and response.status_code != 429:
        count_login(account_of(request.endpoint))
    report_request_ban()
    return response


def count_login(account):
    """After a login form: success -> forget the old mistakes; wrong password -> count it, lock at 5."""
    if account is None:
        return
    logged_in = session.get("login")
    if logged_in and logged_in != getattr(g, "login_before", None):
        FAILS.pop(account, None)                    # a good login forgets the old mistakes
        return
    t = now()
    fails = [old for old in FAILS.get(account, []) if old > t - FAIL_WINDOW] + [t]
    if len(fails) >= MAX_FAILS:
        FAILS.pop(account, None)
        LOCKED[account] = t + LOCK_SECONDS
        write_event(f"LOCK login {account}", "Banned", "Login",
                    f"{len(fails)} wrong passwords in {duration(fails[-1] - fails[0])} "
                    f"(from {stamp(fails[0])[11:]} to {stamp(fails[-1])[11:]}; limit {MAX_FAILS} in "
                    f"{duration(FAIL_WINDOW)}) -> login locked for {duration(LOCK_SECONDS)}, until {stamp(t + LOCK_SECONDS)}")
        flash(f"Too many wrong passwords: login for {account} is locked for {duration(LOCK_SECONDS)}.", "error")
    else:
        FAILS[account] = fails
        if len(fails) >= WARN_FROM:
            flash(f"Wrong password {len(fails)} of {MAX_FAILS} for {account}: {MAX_FAILS - len(fails)} "
                  f"tries left, then the login is locked for {duration(LOCK_SECONDS)}.", "error")


def report_request_ban():
    """access.py bans a client for too many requests. Write ONE audit row when the ban starts, with the numbers."""
    login = session.get("login")
    if not login or login.get("kind") != "client":
        return
    ends = access.BANNED.get(login["id"])
    if not ends or (login["id"], ends) in REPORTED:
        return
    REPORTED.add((login["id"], ends))
    hits = access.HITS.get(login["id"], [])
    first, last = (hits[0], hits[-1]) if hits else (ends - access.BAN_SECONDS,) * 2
    write_event(f"BAN client {login['id']}", "Banned", "Security",
                f"{len(hits)} requests in {last - first:.1f} s (from {stamp(first)[11:]} to {stamp(last)[11:]}; "
                f"limit {access.LIMIT} in {access.WINDOW} s), last page {request.method} {request.path} "
                f"-> banned for {duration(access.BAN_SECONDS)}, until {stamp(ends)}")


# ----- Ban report -----

# 'BAN client 103' -> client 103 (the name comes from CLIENTS); 'LOCK login email x' -> the account
REPORT_SQL = """SELECT a.log_id, a.created_at, a.action, a.detail, c.full_name AS who
FROM audit_log a
LEFT JOIN clients c ON a.action LIKE 'BAN client %' AND c.client_id = CAST(substr(a.action, 12) AS INTEGER)
WHERE a.result = 'Banned' AND (a.action LIKE 'BAN %' OR a.action LIKE 'LOCK %')"""
KINDS = {"requests": ("Too many requests", "a.action LIKE 'BAN %'"),
         "passwords": ("Password guessing", "a.action LIKE 'LOCK %'")}


def client_of(row):
    return int(row["action"].removeprefix("BAN client "))


def blocked_tries(conn, row, until):
    """How many more times the banned person tried while the ban was on (the 429 rows of the normal audit)."""
    if row["action"].startswith("BAN "):
        # result 'Banned' = a request answered with 429 (the ban row itself has actor Guest, so it is not counted)
        return conn.execute("SELECT COUNT(*) FROM audit_log WHERE actor_role = 'Client' AND actor_id = ? "
                            "AND result = 'Banned' AND created_at BETWEEN ? AND ?",
                            (client_of(row), row["created_at"], until)).fetchone()[0]
    account = row["action"].removeprefix("LOCK login ")
    return conn.execute("SELECT COUNT(*) FROM audit_log WHERE category = 'Login' AND http_status = 429 "
                        "AND action NOT LIKE 'LOCK %' AND detail LIKE '%' || ? || '%' AND created_at BETWEEN ? AND ?",
                        (account, row["created_at"], until)).fetchone()[0]


@bp.route("/audit/bans")
def bans():
    kind = request.args.get("kind") if request.args.get("kind") in KINDS else None
    sql = REPORT_SQL + (f" AND {KINDS[kind][1]}" if kind else "") + " ORDER BY a.log_id DESC LIMIT 100;"
    conn = db.connect()
    events = []
    for row in conn.execute(sql).fetchall():
        found = re.search(r"until (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", row["detail"] or "")
        until = found.group(1) if found else row["created_at"]
        if row["action"].startswith("BAN "):
            client_id = client_of(row)
            active = access.BANNED.get(client_id, 0) > now() and stamp(access.BANNED[client_id]) == until
            target, unlock = f"client {client_id}", {"client_id": client_id}
        else:
            target = row["action"].removeprefix("LOCK login ")
            active = LOCKED.get(target, 0) > now() and stamp(LOCKED[target]) == until
            unlock = {"account": target}
        events.append({"row": row, "until": until, "active": active, "target": target, "unlock": unlock,
                       "reason": "Password guessing" if row["action"].startswith("LOCK ") else "Too many requests",
                       "tries": blocked_tries(conn, row, until),
                       "left": duration((datetime.strptime(until, TIME) - datetime.now()).total_seconds())})
    per_person = conn.execute(
        "SELECT CASE WHEN action LIKE 'LOCK %' THEN substr(action, 12) ELSE substr(action, 5) END AS target, "
        "COUNT(*) AS bans, MAX(created_at) AS last FROM audit_log "
        "WHERE result = 'Banned' AND (action LIKE 'BAN %' OR action LIKE 'LOCK %') GROUP BY target ORDER BY bans DESC, last DESC").fetchall()
    counts = dict(conn.execute("SELECT CASE WHEN action LIKE 'LOCK %' THEN 'passwords' ELSE 'requests' END, COUNT(*) "
                               "FROM audit_log WHERE result = 'Banned' AND (action LIKE 'BAN %' OR action LIKE 'LOCK %') "
                               "GROUP BY 1").fetchall())
    conn.close()
    return render_template("bans.html", events=events, per_person=per_person, kinds=KINDS, kind=kind, counts=counts,
                           sql=sql, rules={"limit": access.LIMIT, "window": access.WINDOW, "ban": duration(access.BAN_SECONDS),
                                           "fails": MAX_FAILS, "fail_window": duration(FAIL_WINDOW),
                                           "lock": duration(LOCK_SECONDS)})


@bp.route("/audit/bans/unlock", methods=["POST"])
def unlock():
    """The Admin ends a ban before its time (e.g. the client called and it was a mistake)."""
    account, client_id = request.form.get("account"), request.form.get("client_id", "")
    if account and LOCKED.pop(account, None):
        write_event(f"UNLOCK login {account}", "OK", "Security", f"Login for {account} unlocked by the Admin", 302, by_system=False)
        flash(f"Login for {account} unlocked.", "ok")
    elif client_id.isdigit() and access.BANNED.pop(int(client_id), None):
        access.HITS.pop(int(client_id), None)
        write_event(f"UNBAN client {client_id}", "OK", "Security", f"Client {client_id} unbanned by the Admin", 302, by_system=False)
        flash(f"Client {client_id} unbanned.", "ok")
    else:
        flash("This ban is already over. Nothing was changed.", "error")
    return redirect(url_for("security.bans"))


if hasattr(access, "can_open"):
    @bp.app_context_processor
    def admin_only_menu():
        """The menu uses can_open() of access.py. Here the Audit and Bans links are hidden for everyone except the Admin
        (also for a guest in demo mode), so the menu never shows a page that says "Access denied"."""
        def can_open(endpoint):
            return access.can_open(session.get("login"), endpoint) and (endpoint not in ADMIN_ONLY or is_admin())
        return {"can_open": can_open}

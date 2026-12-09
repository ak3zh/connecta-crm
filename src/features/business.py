"""Several businesses in one account – Almas (Data & Database). Database 2.9.

Example: Aida sells at a wholesale shop AND owns a print house (newspapers, paper, business cards).
She has ONE login (one e-mail or one phone, one password) and switches between her businesses
with the switcher at the top of every page – like switching accounts in Instagram.

  - BUSINESSES: one row per business.
  - BUSINESS_MEMBERS: who works in which business and with which role (M:N of USERS and BUSINESSES).
    Aida is Admin in both; Timur is a manager in both; Dana works only in the wholesale shop.
  - CLIENTS and PRODUCTS have business_id. Orders and tasks belong to the business of their client.
  - Every list (clients, products, orders, tasks, reports) shows only the CHOSEN business: db.business_id().
  - The DATABASE keeps the businesses apart (TRIGGERS in connecta_crm.sql): an order line with a product of
    another business, or a manager who does not work in the business of the client, is rejected.

Pages:
  /business               my businesses, my role in each, "Switch", "Create a new business";
                          for the Admin of the chosen business: its people, their roles, add / remove a person.
  POST /business/switch   choose the business I work in now.
"""
import sqlite3
from contextlib import closing
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

import db
from features.i18n import translate as tr

bp = Blueprint("business", __name__)
NAV = [("business.page", "My businesses")]

ROLES = ("Admin", "Manager", "Warehouse")
STAFF_PAGES = {"business.page", "business.switch", "business.create"}      # every employee may open them

try:
    from features import access
    access.STAFF_OPEN.update(STAFF_PAGES | {"business.add_member", "business.change_role", "business.remove_member"})
    access.SYNC_LOGIN.append(lambda conn, login: sync(conn, login))
except (ImportError, AttributeError):
    pass                                # no access rules: the pages still work in demo mode


MINE_SQL = """SELECT b.business_id, b.name, m.role,
       (SELECT COUNT(*) FROM business_members x WHERE x.business_id = b.business_id) AS people,
       (SELECT COUNT(*) FROM clients c WHERE c.business_id = b.business_id AND c.deleted_at IS NULL) AS clients
FROM business_members m JOIN businesses b ON b.business_id = m.business_id
WHERE m.user_id = ?
ORDER BY b.business_id"""

MEMBERS_SQL = """SELECT u.user_id, u.full_name, u.email, u.phone, m.role
FROM business_members m JOIN users u ON u.user_id = m.user_id
WHERE m.business_id = ?
ORDER BY CASE m.role WHEN 'Admin' THEN 0 WHEN 'Manager' THEN 1 ELSE 2 END, u.full_name"""


def tables_ready(conn):
    """False on an old database without BUSINESS_MEMBERS (then everything is business 1, as before)."""
    try:
        conn.execute("SELECT 1 FROM business_members LIMIT 1")
        return True
    except sqlite3.Error:
        return False


def sync(conn, login):
    """Called by features/access.py before every page. Returns the login with:
    business_id + business (name) + role = the role in THAT business (staff), or the business of the client,
    and system_admin = the owner of the whole system (USERS.role = 'Admin': Tables, SQL, Audit, Backups ...)."""
    if not tables_ready(conn):
        return login
    if login["kind"] == "client":
        row = conn.execute("SELECT c.business_id, b.name FROM clients c JOIN businesses b ON b.business_id = c.business_id "
                           "WHERE c.client_id = ?", (login["id"],)).fetchone()
        if row is None:
            return login
        return {**login, "business_id": row["business_id"], "business": row["name"]}
    rows = conn.execute(MINE_SQL, (login["id"],)).fetchall()
    main_role = conn.execute("SELECT role FROM users WHERE user_id = ?", (login["id"],)).fetchone()
    system_admin = bool(main_role and main_role[0] == "Admin")
    if not rows:                         # an employee who works in no business: keep his main role
        return {**login, "system_admin": system_admin}
    chosen = next((r for r in rows if r["business_id"] == login.get("business_id")), rows[0])
    return {**login, "business_id": chosen["business_id"], "business": chosen["name"], "role": chosen["role"],
            "system_admin": system_admin, "businesses": len(rows)}


def staff_id():
    login = session.get("login") or {}
    return login.get("id") if login.get("kind") == "user" else None


def is_business_admin():
    login = session.get("login") or {}
    return login.get("kind") == "user" and login.get("role") == "Admin"


@bp.app_context_processor
def switcher():
    """The switcher at the top: the businesses of the logged-in employee (or all of them in demo mode)."""
    login = session.get("login") or {}
    if login.get("kind") == "client":
        return {"my_businesses": []}
    try:
        with closing(db.connect()) as conn:
            if not tables_ready(conn):
                return {"my_businesses": []}
            if login.get("kind") == "user":
                rows = conn.execute(MINE_SQL, (login["id"],)).fetchall()
            elif current_app.config.get("DEMO_MODE"):
                rows = conn.execute("SELECT business_id, name, NULL AS role, 0 AS people, 0 AS clients "
                                    "FROM businesses ORDER BY business_id").fetchall()
            else:
                rows = []
    except sqlite3.Error:
        rows = []
    return {"my_businesses": rows, "current_business_id": db.business_id()}


@bp.route("/business")
def page():
    conn = db.connect()
    me = staff_id()
    if me is not None:
        mine = conn.execute(MINE_SQL, (me,)).fetchall()
    else:                                # demo mode without a login: every business
        mine = conn.execute("SELECT business_id, name, NULL AS role, "
                            "(SELECT COUNT(*) FROM business_members x WHERE x.business_id = b.business_id) AS people, "
                            "(SELECT COUNT(*) FROM clients c WHERE c.business_id = b.business_id "
                            "AND c.deleted_at IS NULL) AS clients FROM businesses b ORDER BY business_id").fetchall()
    current = db.business_id()
    members = conn.execute(MEMBERS_SQL, (current,)).fetchall()
    business = conn.execute("SELECT * FROM businesses WHERE business_id = ?", (current,)).fetchone()
    conn.close()
    return render_template("business.html", mine=mine, members=members, business=business, roles=ROLES,
                           can_manage=is_business_admin() or me is None, me=me,
                           mine_sql=MINE_SQL, members_sql=MEMBERS_SQL)


@bp.route("/business/switch", methods=["POST"])
def switch():
    wanted = request.form.get("business_id", type=int)
    conn = db.connect()
    login = session.get("login")
    if login and login["kind"] == "user":
        row = conn.execute("SELECT b.name, m.role FROM business_members m JOIN businesses b "
                           "ON b.business_id = m.business_id WHERE m.user_id = ? AND m.business_id = ?",
                           (login["id"], wanted)).fetchone()
    else:
        row = conn.execute("SELECT name, NULL AS role FROM businesses WHERE business_id = ?", (wanted,)).fetchone()
    conn.close()
    if row is None:
        flash(tr("You do not work in this business. Nothing was changed."), "error")
        return redirect(request.referrer or url_for("home"))
    if login:
        session["login"] = {**login, "business_id": wanted, "business": row["name"], "role": row["role"] or login["role"]}
    else:
        session["business_id"] = wanted
    flash(tr("You are working in {name} now", name=row['name'])
          + (" " + tr("as {role}.", role=tr(row["role"])) if row["role"] else "."), "ok")
    return redirect(url_for("home"))


@bp.route("/business/new", methods=["POST"])
def create():
    name = " ".join(request.form.get("name", "").split())
    me = staff_id()
    if me is None:
        flash(tr("Log in as an employee to create a business."), "error")
        return redirect(url_for("business.page"))
    conn = db.connect()
    conn.execute("BEGIN")                # the business + me as its Admin: together or not at all
    try:
        new_id = conn.execute("SELECT COALESCE(MAX(business_id), 0) + 1 FROM businesses").fetchone()[0]
        conn.execute("INSERT INTO businesses (business_id, name, created_at) VALUES (?, ?, ?)",
                     (new_id, name or None, datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.execute("INSERT INTO business_members (business_id, user_id, role) VALUES (?, ?, 'Admin')", (new_id, me))
        conn.execute("COMMIT")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        conn.close()
        flash(f"The business was not created: write its name. ({e})", "error")
        return redirect(url_for("business.page"))
    conn.close()
    login = session["login"]
    session["login"] = {**login, "business_id": new_id, "business": name, "role": "Admin"}
    flash(tr("Business '{name}' created: 1 row in BUSINESSES + you are its Admin in BUSINESS_MEMBERS. "
             "You are working in it now – add the first client and products.", name=name), "ok")
    return redirect(url_for("home"))


def only_admin():
    if not is_business_admin() and not (current_app.config.get("DEMO_MODE") and not session.get("login")):
        abort(403)


@bp.route("/business/members", methods=["POST"])
def add_member():
    """Add a person who ALREADY has an account (his e-mail or phone) to the chosen business.
    A new person gets an invitation by e-mail instead (Invite page, features/accounts.py)."""
    only_admin()
    typed, role = request.form.get("login", "").strip(), request.form.get("role")
    conn = db.connect()
    user = conn.execute("SELECT user_id, full_name FROM users WHERE lower(email) = ? OR phone = ?",
                        (typed.lower(), typed.replace(" ", ""))).fetchone()
    if user is None:
        conn.close()
        flash(tr("No account with '{login}'. Invite a new person on the Invite page: he gets an e-mail.", login=typed), "error")
        return redirect(url_for("business.page"))
    try:
        conn.execute("INSERT INTO business_members (business_id, user_id, role) VALUES (?, ?, ?)",
                     (db.business_id(), user["user_id"], role))
        flash(tr("{name} now works here as {role} (1 row in BUSINESS_MEMBERS). "
                 "He uses the same login and switches at the top.", name=user['full_name'], role=tr(role)), "ok")
    except sqlite3.IntegrityError as e:
        flash(tr("This person already works in this business.") if "UNIQUE" in str(e) or "PRIMARY" in str(e)
              else tr("Not added: choose a role ({e}).", e=e), "error")
    finally:
        conn.close()
    return redirect(url_for("business.page"))


@bp.route("/business/members/<int:user_id>/role", methods=["POST"])
def change_role(user_id):
    only_admin()
    role = request.form.get("role")
    conn = db.connect()
    try:
        changed = conn.execute("UPDATE business_members SET role = ? WHERE business_id = ? AND user_id = ?",
                               (role, db.business_id(), user_id)).rowcount
        flash(tr("Role changed to {role}.", role=tr(role)) if changed else tr("This person does not work in this business."),
              "ok" if changed else "error")
    except sqlite3.IntegrityError as e:
        flash(rule_text(e), "error")
    finally:
        conn.close()
    return redirect(url_for("business.page"))


@bp.route("/business/members/<int:user_id>/remove", methods=["POST"])
def remove_member(user_id):
    only_admin()
    conn = db.connect()
    try:
        removed = conn.execute("DELETE FROM business_members WHERE business_id = ? AND user_id = ?",
                               (db.business_id(), user_id)).rowcount
        flash(tr("The person does not work in this business any more (his account and other businesses stay).")
              if removed else tr("This person does not work in this business."), "ok" if removed else "error")
    except sqlite3.IntegrityError as e:
        flash(rule_text(e), "error")
    finally:
        conn.close()
    return redirect(url_for("business.page"))


def rule_text(error):
    text = str(error)
    if "keep at least one Admin" in text:
        return "Business rule (TRIGGER): a business must keep at least one Admin. Nothing was changed."
    if "still has clients" in text:
        return ("Business rule (TRIGGER): this person still has clients in this business. "
                "Give them to another manager first. Nothing was changed.")
    if "FOREIGN KEY" in text:
        return ("FOREIGN KEY rule: this person still has clients, orders or tasks in this business. "
                "Give them to somebody else first. Nothing was changed.")
    if "CHECK" in text:
        return "CHECK rule: the role can only be Admin, Manager or Warehouse. Nothing was changed."
    return f"The database said no: {text}. Nothing was changed."

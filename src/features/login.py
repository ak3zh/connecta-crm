"""Login page – Aslanbek (Application & Development).

Two ways to log in, both with a password:
  - staff (Admin, Manager, Warehouse): email OR phone from USERS + password (phone since Database 2.9);
  - client: phone from CLIENTS (phone is UNIQUE) + password.
The password is NEVER saved. USERS and CLIENTS keep only password_hash
(werkzeug: scrypt + a random salt). At login we hash what was typed and compare.
Who is logged in is kept in the session:
  session["login"] = {"kind": "user" or "client", "id": ..., "name": ..., "role": "Admin" / "Manager" / "Warehouse" / "Client"}
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import db
from features.i18n import translate as tr

bp = Blueprint("login", __name__)

WRONG = "Wrong login or password."     # the same message for both cases: do not tell which part was wrong


def password_ok(row, password):
    """True if the row exists, has a password and the typed password matches its hash."""
    return row is not None and row["password_hash"] is not None and check_password_hash(row["password_hash"], password)


@bp.route("/login")
def login_page():
    conn = db.connect()
    users = conn.execute("SELECT user_id, full_name, email, role FROM users ORDER BY user_id").fetchall()
    conn.close()
    return render_template("login.html", users=users)


@bp.route("/login/staff", methods=["POST"])
def staff_login():
    conn = db.connect()
    typed = request.form.get("email", "").strip()
    # the same login for all businesses of this person: e-mail or (Database 2.9) phone
    user = conn.execute("SELECT user_id, full_name, role, password_hash FROM users WHERE lower(email) = ? OR phone = ?",
                        (typed.lower(), typed.replace(" ", ""))).fetchone()
    conn.close()
    if not password_ok(user, request.form.get("password", "")):
        flash(tr(WRONG), "error")
        return redirect(url_for("login.login_page"))
    session["login"] = {"kind": "user", "id": user["user_id"], "name": user["full_name"], "role": user["role"]}
    flash(tr("Logged in as {name} ({role}). The password was checked against its hash.", name=user['full_name'],
             role=tr(user['role'])), "ok")
    return redirect(url_for("home"))


@bp.route("/login/client", methods=["POST"])
def client_login():
    conn = db.connect()
    # a deleted client (soft delete, deleted_at is not NULL) cannot log in
    # the client types his phone or (since Database 2.8) his e-mail
    typed = request.form.get("phone", "").strip()
    client = conn.execute("SELECT client_id, full_name, password_hash FROM clients "
                          "WHERE (phone = ? OR lower(email) = ?) AND deleted_at IS NULL",
                          (typed.replace(" ", ""), typed.lower())).fetchone()
    conn.close()
    if client is not None and client["password_hash"] is None:
        flash("This client has no online account yet (password_hash is NULL).", "error")
        return redirect(url_for("login.login_page"))
    if not password_ok(client, request.form.get("password", "")):
        flash(tr(WRONG), "error")
        return redirect(url_for("login.login_page"))
    session["login"] = {"kind": "client", "id": client["client_id"], "name": client["full_name"], "role": "Client"}
    flash(tr("Logged in as client {name}.", name=client['full_name']), "ok")
    return redirect(url_for("home"))


@bp.route("/logout", methods=["POST"])
def logout():
    session.pop("login", None)
    flash(tr("Logged out."), "ok")
    return redirect(url_for("home"))

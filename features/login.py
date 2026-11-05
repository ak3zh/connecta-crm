"""Login page – Aslanbek (Application & Development).

Two ways to log in:
  - staff (Admin or Manager): choose your account from USERS (found by email);
  - client: type your phone number, it is found in CLIENTS (phone is UNIQUE).
Who is logged in is kept in the session:
  session["login"] = {"kind": "user" or "client", "id": ..., "name": ..., "role": "Admin" / "Manager" / "Client"}
Demo version: no passwords yet (our tables have no password column). Passwords are a next step.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

import db

bp = Blueprint("login", __name__)


@bp.route("/login")
def login_page():
    conn = db.connect()
    users = conn.execute("SELECT user_id, full_name, email, role FROM users ORDER BY user_id").fetchall()
    conn.close()
    return render_template("login.html", users=users)


@bp.route("/login/staff", methods=["POST"])
def staff_login():
    conn = db.connect()
    user = conn.execute("SELECT user_id, full_name, role FROM users WHERE email = ?",
                        (request.form.get("email", "").strip(),)).fetchone()
    conn.close()
    if user is None:
        flash("No user with this email in USERS.", "error")
        return redirect(url_for("login.login_page"))
    session["login"] = {"kind": "user", "id": user["user_id"], "name": user["full_name"], "role": user["role"]}
    flash(f"Logged in as {user['full_name']} ({user['role']}).", "ok")
    return redirect(url_for("home"))


@bp.route("/login/client", methods=["POST"])
def client_login():
    conn = db.connect()
    client = conn.execute("SELECT client_id, full_name FROM clients WHERE phone = ?",
                          (request.form.get("phone", "").strip(),)).fetchone()
    conn.close()
    if client is None:
        flash("No client with this phone in CLIENTS.", "error")
        return redirect(url_for("login.login_page"))
    session["login"] = {"kind": "client", "id": client["client_id"], "name": client["full_name"], "role": "Client"}
    flash(f"Logged in as client {client['full_name']}.", "ok")
    return redirect(url_for("home"))


@bp.route("/logout", methods=["POST"])
def logout():
    session.pop("login", None)
    flash("Logged out.", "ok")
    return redirect(url_for("home"))

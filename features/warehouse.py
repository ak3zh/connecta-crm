"""Warehouse – Danil (Testing, Analytics & Integration).

A warehouse employee:
  - registers (a new row in USERS with role 'Warehouse'; the password is saved only as a hash);
  - logs in with email + password;
  - sees the list of existing products;
  - creates a new product from zero (price > 0 is checked by the DATABASE, not by Python);
  - receives a delivery: chooses a product, its price and current stock appear automatically,
    types how many items arrived -> stock_quantity = stock_quantity + arrived.
"""
import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db

bp = Blueprint("warehouse", __name__, url_prefix="/warehouse")
NAV = [("warehouse.dashboard", "Warehouse")]

STAFF = ("Warehouse", "Admin")          # who may work on the warehouse page


def staff_logged_in():
    login = session.get("login")
    return login is not None and login["kind"] == "user" and login["role"] in STAFF


@bp.route("/", methods=["GET"])
def dashboard():
    if not staff_logged_in():
        flash("Please log in as a warehouse employee.", "error")
        return redirect(url_for("warehouse.login"))
    conn = db.connect()
    products = conn.execute("SELECT * FROM products ORDER BY product_id").fetchall()
    conn.close()
    return render_template("warehouse_dashboard.html", products=products)


@bp.route("/register", methods=["GET", "POST"])
def register():
    form = request.form.to_dict() if request.method == "POST" else {}
    error = None
    if request.method == "POST":
        password = form.get("password", "")
        if len(password) < 8:
            # The database cannot check this: it never sees the password, only the hash
            error = "Password must have at least 8 characters."
        else:
            conn = db.connect()
            user_id = conn.execute("SELECT COALESCE(MAX(user_id), 0) + 1 FROM users").fetchone()[0]
            try:
                conn.execute("INSERT INTO users (user_id, full_name, email, role, password_hash) "
                             "VALUES (?, ?, ?, 'Warehouse', ?)",
                             (user_id, form.get("full_name", "").strip() or None,
                              form.get("email", "").strip().lower() or None, generate_password_hash(password)))
                flash(f"Account created: user {user_id} with role Warehouse. Only the password hash was saved.", "ok")
                return redirect(url_for("warehouse.login"))
            except sqlite3.IntegrityError as e:
                if "UNIQUE" in str(e):
                    error = "UNIQUE rule: this email is already registered."
                elif "email LIKE" in str(e):
                    error = "CHECK rule: email must look like name@domain.kz."
                else:
                    error = "NOT NULL rule: full name and email are required."
                error += " Nothing was saved."
            finally:
                conn.close()
    return render_template("warehouse_register.html", form=form, error=error)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        conn = db.connect()
        user = conn.execute("SELECT user_id, full_name, role, password_hash FROM users WHERE email = ?",
                            (request.form.get("email", "").strip().lower(),)).fetchone()
        conn.close()
        if user and user["role"] in STAFF and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session["login"] = {"kind": "user", "id": user["user_id"], "name": user["full_name"], "role": user["role"]}
            return redirect(url_for("warehouse.dashboard"))
        flash("Wrong email or password, or this account is not warehouse staff.", "error")
    return render_template("warehouse_login.html")


@bp.route("/products", methods=["POST"])
def create_product():
    if not staff_logged_in():
        return redirect(url_for("warehouse.login"))
    f = request.form
    conn = db.connect()
    product_id = conn.execute("SELECT COALESCE(MAX(product_id), 0) + 1 FROM products").fetchone()[0]
    try:
        # No price check in Python: CHECK (price > 0) in the database rejects 0 or less
        conn.execute("INSERT INTO products (product_id, product_name, price, stock_quantity, barcode) "
                     "VALUES (?, ?, ?, ?, ?)",
                     (product_id, f.get("product_name", "").strip() or None,
                      f.get("price") or None, f.get("stock_quantity") or None, db.new_barcode(product_id)))
        flash(f"Product {product_id} '{f['product_name'].strip()}' created.", "ok")
    except sqlite3.IntegrityError as e:
        if "price > 0" in str(e):
            rule = "CHECK rule: price must be greater than 0."
        elif "stock_quantity >= 0" in str(e):
            rule = "CHECK rule: stock cannot be negative."
        else:
            rule = "NOT NULL rule: name, price and stock are required."
        flash(f"{rule} SQLite error: {e}. Nothing was saved.", "error")
    finally:
        conn.close()
    return redirect(url_for("warehouse.dashboard"))


@bp.route("/receive", methods=["POST"])
def receive_stock():
    if not staff_logged_in():
        return redirect(url_for("warehouse.login"))
    try:
        arrived = int(request.form.get("arrived", ""))
    except ValueError:
        arrived = 0
    if arrived < 1:
        # A delivery cannot be 0 or negative (that would be a write-off, not a delivery)
        flash("How many items arrived must be a whole number of 1 or more. Nothing was changed.", "error")
        return redirect(url_for("warehouse.dashboard"))
    conn = db.connect()
    # Add to the old stock, do not overwrite it: 8 in stock + 10 arrived = 18
    changed = conn.execute("UPDATE products SET stock_quantity = stock_quantity + ? WHERE product_id = ?",
                           (arrived, request.form.get("product_id"))).rowcount
    conn.close()
    if changed:
        flash(f"Delivery received: +{arrived} items "
              f"(UPDATE products SET stock_quantity = stock_quantity + {arrived}).", "ok")
    else:
        flash("Choose a product first. Nothing was changed.", "error")
    return redirect(url_for("warehouse.dashboard"))


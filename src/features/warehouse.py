"""Warehouse – Danil (Testing, Analytics & Integration).

A warehouse employee:
  - registers (a new row in USERS with role 'Warehouse'; the password is saved only as a hash);
  - logs in with email + password;
  - searches and filters the products: by name or barcode, low stock / out of stock, sorted;
  - SCANS a barcode (a USB scanner types the 13 digits + Enter, or the phone/laptop camera reads it,
    or the digits are typed by hand) -> the product, its price and current stock appear automatically;
  - receives a delivery: types how many items arrived -> stock_quantity = stock_quantity + arrived;
  - creates a new product from zero (price > 0, unique 13-digit barcode are checked by the DATABASE).
Several businesses (Database 2.9): the list, the scan and the deliveries are only for the products of the
business chosen at the top (db.business_id()); a new product belongs to this business.
"""
import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from markupsafe import Markup
from werkzeug.security import check_password_hash, generate_password_hash

import db

bp = Blueprint("warehouse", __name__, url_prefix="/warehouse")
NAV = [("warehouse.dashboard", "Warehouse")]

STAFF = ("Warehouse", "Admin")          # who may work on the warehouse page
LOW_STOCK = 10                          # fewer than 10 items = time to order more

# Filter chips. Only these keys are accepted, so no text from the URL ever goes into the SQL itself.
STOCK_FILTERS = {"all": ("All", "1 = 1"),
                 "low": (f"Low stock (< {LOW_STOCK})", f"stock_quantity < {LOW_STOCK}"),
                 "out": ("Out of stock", "stock_quantity = 0")}
SORTS = {"id": ("ID", "product_id"),
         "name": ("Name A–Z", "product_name"),
         "stock": ("Stock: lowest first", "stock_quantity, product_name"),
         "price": ("Price: highest first", "price DESC, product_name")}


def has_businesses(conn):
    try:
        conn.execute("SELECT 1 FROM business_members LIMIT 1")
        return True
    except sqlite3.Error:
        return False


def staff_logged_in():
    login = session.get("login")
    return login is not None and login["kind"] == "user" and login["role"] in STAFF


def view_args():
    """Search, filter and sort of the list, kept after every action so the list does not jump back."""
    args = {"q": request.values.get("q", "").strip(),
            "stock": request.values.get("stock", "all"),
            "sort": request.values.get("sort", "id")}
    if args["stock"] not in STOCK_FILTERS:
        args["stock"] = "all"
    if args["sort"] not in SORTS:
        args["sort"] = "id"
    return args


def keep():
    """The same as view_args(), without the default values, for short links: /warehouse/?stock=low"""
    return {key: value for key, value in view_args().items() if value not in ("", "all", "id")}


def clean_barcode(text):
    """A scanner sends only digits; a person may type spaces or dashes: 487 0123 000029 -> 4870123000029."""
    return "".join(ch for ch in (text or "") if not ch.isspace() and ch != "-")


def why_not_found(code):
    """Explain why a scanned / typed barcode found nothing."""
    if not code.isdigit():
        return "A barcode has only digits."
    if len(code) != 13:
        return f"A barcode has 13 digits, this one has {len(code)}."
    if not db.ean13_ok(code):
        return "The last (check) digit does not match the other 12 – probably a typing mistake."
    return "No product has this barcode yet. You can create it on the right – the barcode is already filled in."


# EAN-13 drawn as bars, so the barcode can be seen and scanned from the screen.
# Each digit becomes 7 thin stripes (1 = black). The first digit chooses the L/G pattern of the left half.
L_CODE = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
G_CODE = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
R_CODE = ["1110010", "1100110", "1101100", "1000010", "1011100", "1001110", "1010000", "1000100", "1001000", "1110100"]
LEFT_PATTERN = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def barcode_svg(code):
    """<svg> with the bars of a 13-digit barcode (95 stripes + white margins). Empty if the code is not 13 digits."""
    if len(code) != 13 or not code.isdigit():
        return ""
    digits = [int(d) for d in code]
    left = "".join((L_CODE if kind == "L" else G_CODE)[d] for kind, d in zip(LEFT_PATTERN[digits[0]], digits[1:7]))
    right = "".join(R_CODE[d] for d in digits[7:])
    stripes = "101" + left + "01010" + right + "101"
    margin = 11
    bars = "".join(f'<rect x="{margin + i}" y="0" width="1" height="50"/>' for i, bit in enumerate(stripes) if bit == "1")
    return Markup(f'<svg class="barcode-img" viewBox="0 0 {95 + 2 * margin} 62" role="img" aria-label="Barcode {code}">'
                  f'<rect width="100%" height="100%" fill="#fff"/><g fill="#000">{bars}</g>'
                  f'<text x="50%" y="60" text-anchor="middle" font-size="9" font-family="monospace" fill="#000">'
                  f'{code}</text></svg>')


@bp.route("/", methods=["GET"])
def dashboard():
    if not staff_logged_in():
        flash("Please log in as a warehouse employee.", "error")
        return redirect(url_for("warehouse.login"))
    args = view_args()
    code = clean_barcode(request.args.get("barcode"))
    conn = db.connect()

    # Search by part of the name OR part of the barcode. The text goes in as a ? parameter (no SQL injection).
    biz = db.business_id()
    products = conn.execute(
        f"SELECT * FROM products "
        f"WHERE business_id = ? AND (product_name LIKE '%' || ? || '%' OR barcode LIKE '%' || ? || '%') "
        f"AND {STOCK_FILTERS[args['stock']][1]} ORDER BY {SORTS[args['sort']][1]}",
        (biz, args["q"], args["q"])).fetchall()
    numbers = conn.execute(f"SELECT COUNT(*) AS all_, SUM(stock_quantity < {LOW_STOCK}) AS low, "
                           f"SUM(stock_quantity = 0) AS out FROM products WHERE business_id = ?", (biz,)).fetchone()

    found, scan_error = None, None
    if code:
        found = conn.execute("SELECT * FROM products WHERE barcode = ? AND business_id = ?", (code, biz)).fetchone()
        if found is None:
            other = conn.execute("SELECT 1 FROM products WHERE barcode = ?", (code,)).fetchone()
            scan_error = ("This barcode belongs to a product of another business. Switch the business at the top."
                          if other else why_not_found(code))
    conn.close()
    counts = {"all": numbers["all_"], "low": numbers["low"] or 0, "out": numbers["out"] or 0}
    return render_template("warehouse_dashboard.html", products=products, args=args, counts=counts,
                           filters=STOCK_FILTERS, sorts=SORTS, low_stock=LOW_STOCK, code=code, found=found,
                           scan_error=scan_error, new_code=code if scan_error and db.ean13_ok(code) else "",
                           barcode_svg=barcode_svg)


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
                conn.execute("BEGIN")             # the account + its place in the business: together
                conn.execute("INSERT INTO users (user_id, full_name, email, role, password_hash) "
                             "VALUES (?, ?, ?, 'Warehouse', ?)",
                             (user_id, form.get("full_name", "").strip() or None,
                              form.get("email", "").strip().lower() or None, generate_password_hash(password)))
                if has_businesses(conn):          # Database 2.9: he works in the warehouse of business 1
                    conn.execute("INSERT INTO business_members (business_id, user_id, role) VALUES (1, ?, 'Warehouse')",
                                 (user_id,))
                conn.execute("COMMIT")
                flash(f"Account created: user {user_id} with role Warehouse. Only the password hash was saved.", "ok")
                return redirect(url_for("warehouse.login"))
            except sqlite3.IntegrityError as e:
                conn.execute("ROLLBACK")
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
    code = clean_barcode(f.get("barcode"))
    # Python checks only the check digit (the database cannot count it). Length, digits only,
    # "no duplicates" and "price > 0" are rules of the DATABASE: CHECK and UNIQUE in connecta_crm.sql.
    if len(code) == 13 and code.isdigit() and not db.ean13_ok(code):
        flash(f"Barcode {code}: the last (check) digit does not match – probably a typing mistake. Nothing was saved.",
              "error")
        return redirect(url_for("warehouse.dashboard", **keep()))
    conn = db.connect()
    product_id = conn.execute("SELECT COALESCE(MAX(product_id), 0) + 1 FROM products").fetchone()[0]
    code = code or db.new_barcode(product_id)                  # empty field = our own 200... shop barcode
    try:
        conn.execute("INSERT INTO products (product_id, product_name, price, stock_quantity, barcode, business_id) "
                     "VALUES (?, ?, ?, ?, ?, ?)",
                     (product_id, f.get("product_name", "").strip() or None,
                      f.get("price") or None, f.get("stock_quantity") or None, code, db.business_id()))
        flash(f"Product {product_id} '{f['product_name'].strip()}' created with barcode {code}.", "ok")
        return redirect(url_for("warehouse.dashboard", barcode=code, **keep()))
    except sqlite3.IntegrityError as e:
        if "products.barcode" in str(e):
            rule = "UNIQUE rule: this barcode already belongs to another product."
        elif "length(barcode)" in str(e):
            rule = "CHECK rule: a barcode must be exactly 13 digits."
        elif "price > 0" in str(e):
            rule = "CHECK rule: price must be greater than 0."
        elif "stock_quantity >= 0" in str(e):
            rule = "CHECK rule: stock cannot be negative."
        else:
            rule = "NOT NULL rule: name, price and stock are required."
        flash(f"{rule} SQLite error: {e}. Nothing was saved.", "error")
    finally:
        conn.close()
    return redirect(url_for("warehouse.dashboard", **keep()))


@bp.route("/receive", methods=["POST"])
def receive_stock():
    if not staff_logged_in():
        return redirect(url_for("warehouse.login"))
    code = clean_barcode(request.form.get("barcode"))
    try:
        arrived = int(request.form.get("arrived", ""))
    except ValueError:
        arrived = 0
    if arrived < 1:
        # A delivery cannot be 0 or negative (that would be a write-off, not a delivery)
        flash("How many items arrived must be a whole number of 1 or more. Nothing was changed.", "error")
        return redirect(url_for("warehouse.dashboard", barcode=code or None, **keep()))
    conn = db.connect()
    # Add to the old stock, do not overwrite it: 8 in stock + 10 arrived = 18.
    # RETURNING gives back the new row from the same statement, so we can show "8 -> 18".
    row = conn.execute("UPDATE products SET stock_quantity = stock_quantity + ? WHERE barcode = ? AND business_id = ? "
                       "RETURNING product_name, stock_quantity", (arrived, code, db.business_id())).fetchone()
    conn.close()
    if row:
        flash(f"Delivery received: {row['product_name']} {row['stock_quantity'] - arrived} + {arrived} = "
              f"{row['stock_quantity']} in stock (UPDATE products SET stock_quantity = stock_quantity + {arrived} "
              f"WHERE barcode = '{code}').", "ok")
    else:
        flash("Scan or type the barcode of a product first. Nothing was changed.", "error")
    return redirect(url_for("warehouse.dashboard", **keep()))

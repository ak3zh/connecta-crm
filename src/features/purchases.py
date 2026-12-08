"""What to buy: suppliers and purchases – Akezhan (database and orders). Database 3.0.

Page /purchases (the owner, managers and the storekeeper):
  1) "What to buy": for every product – how many were sold in the last DAYS days (cancelled orders do not count),
     sold per day, how many days the stock lasts, and how long the supplier brings it (SUPPLIERS.lead_days).
     Buy when the stock ends before a new delivery can come (+ BUFFER days); how many = enough for the delivery
     time + COVER days, minus what is on the shelf. Example: 12 sold in 30 days = 0.4 a day, 8 on the shelf,
     the supplier brings in 5 days: 8 / 0.4 = 20 days > 5 + 3, so nothing yet.
     Grouped by supplier, with the order sum (cost price × quantity) and a ready WhatsApp text in Russian / Kazakh.
  2) Suppliers of the business (add one: name, phone, days to deliver).
  3) The cost price and supplier of every product (PRODUCTS.cost_price, supplier_id): the profit report uses them.
The DATABASE keeps the rules: cost price > 0, days 1..60, the phone +7..., and a product gets a supplier only of its
own business (TRIGGER business_product_supplier).
"""
import math
import sqlite3
from contextlib import closing
from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for

import db
import kz

bp = Blueprint("purchases", __name__)
NAV = [("purchases.page", "What to buy")]

DAYS, COVER, BUFFER, NO_SUPPLIER_DAYS = 30, 14, 3, 7
PAGES = {"purchases.page", "purchases.add_supplier", "purchases.save_product"}
try:
    from features import access
    access.WAREHOUSE_OPEN.update(PAGES)              # the storekeeper sees the shelf: he may open it too
except (ImportError, AttributeError):
    pass

PRODUCTS_SQL = """SELECT p.product_id, p.product_name, p.price, p.cost_price, p.stock_quantity, p.supplier_id,
       s.name AS supplier, s.phone AS supplier_phone, s.lead_days,
       (SELECT COALESCE(SUM(oi.quantity), 0) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
        WHERE oi.product_id = p.product_id AND o.status <> 'Cancelled'
          AND o.order_date > ? AND o.order_date <= ?) AS sold
FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
WHERE p.business_id = ?
ORDER BY p.product_name"""

SUPPLIERS_SQL = """SELECT s.supplier_id, s.name, s.phone, s.lead_days,
       (SELECT COUNT(*) FROM products p WHERE p.supplier_id = s.supplier_id) AS products
FROM suppliers s WHERE s.business_id = ? ORDER BY s.name"""


def plan(product, days=DAYS, cover=COVER, buffer=BUFFER):
    """For one product row: per day, days left, and how many to buy (0 = enough on the shelf)."""
    per_day = product["sold"] / days
    lead = product["lead_days"] or NO_SUPPLIER_DAYS
    stock = product["stock_quantity"]
    days_left = stock / per_day if per_day else None
    must = per_day > 0 and days_left <= lead + buffer
    buy = max(math.ceil(per_day * (lead + cover)) - stock, 1) if must else 0
    return {"per_day": per_day, "lead": lead, "days_left": days_left, "buy": buy}


def to_buy(conn, biz, today=None, days=DAYS):
    """What to buy, grouped by supplier: [{supplier, phone, lead_days, items, sum, messages}], the biggest sum first.
    Products without a supplier come last (supplier None)."""
    today = today or date.today()
    since = (today - timedelta(days=days)).isoformat()
    groups = {}
    business = conn.execute("SELECT name FROM businesses WHERE business_id = ?", (biz,)).fetchone()
    for product in conn.execute(PRODUCTS_SQL, (since, today.isoformat(), biz)).fetchall():
        item = {**dict(product), **plan(product, days)}
        if not item["buy"]:
            continue
        group = groups.setdefault(product["supplier_id"], {"supplier": product["supplier"], "phone": product["supplier_phone"],
                                                           "lead_days": product["lead_days"], "items": [], "sum": 0.0,
                                                           "no_cost": 0})
        group["items"].append(item)
        if product["cost_price"] is None:
            group["no_cost"] += 1
        else:
            group["sum"] += float(product["cost_price"]) * item["buy"]
    result = sorted(groups.values(), key=lambda g: (g["supplier"] is None, -g["sum"]))
    for group in result:
        group["items"].sort(key=lambda i: (i["days_left"], i["product_name"]))
        lines = [(i["product_name"], i["buy"]) for i in group["items"]]
        group["messages"] = {lang: kz.wa_link(group["phone"], kz.supplier_message(lang, group["supplier"],
                                                                                  business[0] if business else "", lines))
                             for lang in ("ru", "kk")} if group["supplier"] and group["phone"] else {}
    return result


@bp.route("/purchases")
def page():
    biz = db.business_id()
    today = date.today()
    with closing(db.connect()) as conn:
        groups = to_buy(conn, biz, today)
        suppliers = conn.execute(SUPPLIERS_SQL, (biz,)).fetchall()
        products = conn.execute(PRODUCTS_SQL, ((today - timedelta(days=DAYS)).isoformat(), today.isoformat(),
                                               biz)).fetchall()
    return render_template("purchases.html", groups=groups, suppliers=suppliers, products=products,
                           days=DAYS, cover=COVER, buffer=BUFFER, since=today - timedelta(days=DAYS), today=today,
                           total=sum(g["sum"] for g in groups), lines=sum(len(g["items"]) for g in groups),
                           no_cost=sum(1 for p in products if p["cost_price"] is None))


def rule_text(error):
    text = str(error)
    if "another business" in text:
        return "this supplier works with another business"
    if "phone" in text:
        return "the phone must be +7 and 10 digits, e.g. +77017001001"
    if "lead_days" in text:
        return "days to deliver must be from 1 to 60"
    if "cost_price" in text:
        return "the cost price must be more than 0"
    if "name" in text:
        return "write the name of the supplier"
    return text


@bp.route("/purchases/suppliers", methods=["POST"])
def add_supplier():
    name = " ".join(request.form.get("name", "").split())
    phone = request.form.get("phone", "").replace(" ", "").replace("-", "") or None
    lead = request.form.get("lead_days", type=int)
    with closing(db.connect()) as conn:
        try:
            conn.execute("INSERT INTO suppliers (supplier_id, business_id, name, phone, lead_days) "
                         "VALUES ((SELECT COALESCE(MAX(supplier_id), 0) + 1 FROM suppliers), ?, ?, ?, ?)",
                         (db.business_id(), name, phone, lead if lead is not None else 0))
        except sqlite3.IntegrityError as e:
            flash(f"The supplier was not added: {rule_text(e)}.", "error")
            return redirect(url_for("purchases.page") + "#suppliers")
    flash(f"Supplier {name} added. Now choose the products he brings (Cost prices below).", "ok")
    return redirect(url_for("purchases.page") + "#suppliers")


@bp.route("/purchases/products/<int:product_id>", methods=["POST"])
def save_product(product_id):
    cost = request.form.get("cost_price", "").replace(" ", "").replace(",", ".")
    supplier = request.form.get("supplier_id", type=int)
    try:
        cost = float(cost) if cost else None
    except ValueError:
        flash("The cost price must be a number, e.g. 9000.", "error")
        return redirect(url_for("purchases.page") + "#costs")
    with closing(db.connect()) as conn:
        try:
            changed = conn.execute("UPDATE products SET cost_price = ?, supplier_id = ? "
                                   "WHERE product_id = ? AND business_id = ?",
                                   (cost, supplier, product_id, db.business_id())).rowcount
        except sqlite3.IntegrityError as e:
            flash(f"Not saved: {rule_text(e)}.", "error")
            return redirect(url_for("purchases.page") + "#costs")
    flash("Saved." if changed else "No such product in this business.", "ok" if changed else "error")
    return redirect(url_for("purchases.page") + "#costs")

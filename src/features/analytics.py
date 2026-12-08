"""ABC analysis, profit and the files for the accountant – Akezhan (database and orders). Database 3.0.

Pages (only the owner (Admin) of the business: they show the money of the whole business):
  /reports/abc     ABC analysis of products and clients for the chosen months: sorted by revenue, a running share;
                   A = the first ones that give 80 % of the revenue, B = the next 15 %, C = the last 5 %.
                   Below: products that did not sell at all – the money that lies on the shelf (stock × cost price).
  /reports/profit  profit = revenue − cost (PRODUCTS.cost_price × quantity) per product and per client, the margin.
                   A product without a cost price is not counted, and the page says how much revenue that is.
  /accounting      "For the accountant": the CSV files (opened by Excel) of orders, payments and debts for a month,
                   and the VAT setting of the business (BUSINESSES.vat_payer: VAT 16 % in Kazakhstan from 2026).
Cancelled orders are not sales: every number here leaves them out, like the views of the sales report.
"""
import csv
import io
import re
from contextlib import closing
from datetime import date, timedelta

from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, session, url_for

import db

bp = Blueprint("analytics", __name__)
NAV = [("analytics.abc", "ABC analysis"), ("analytics.profit", "Profit"), ("analytics.accounting", "For the accountant")]

PAGES = {"analytics.abc", "analytics.profit", "analytics.accounting", "analytics.export", "analytics.set_vat"}
try:
    from features import access
    access.MANAGER_CLOSED.update(PAGES)              # money of the whole business: only the owner (Admin)
except ImportError:
    pass

MONTH = re.compile(r"^\d{4}-\d{2}$")
A_UP_TO, B_UP_TO = 80, 95                            # % of the revenue: A = first 80 %, B = up to 95 %, C = the rest

MONTHS_SQL = """SELECT DISTINCT strftime('%Y-%m', o.order_date) AS month
FROM orders o JOIN clients c ON c.client_id = o.client_id
WHERE c.business_id = ? ORDER BY 1"""

PRODUCT_SALES_SQL = """SELECT product_id, product_name, SUM(quantity) AS quantity, SUM(revenue) AS revenue
FROM v_product_sales WHERE business_id = ? AND month BETWEEN ? AND ?
GROUP BY product_id, product_name ORDER BY revenue DESC, product_name"""

CLIENT_SALES_SQL = """SELECT client_id, client, company_name, SUM(orders) AS orders, SUM(revenue) AS revenue
FROM v_client_sales WHERE business_id = ? AND month BETWEEN ? AND ?
GROUP BY client_id, client, company_name ORDER BY revenue DESC, client"""

# Products of the business that did not sell in the period (stock that does not move)
NOT_SOLD_SQL = """SELECT p.product_id, p.product_name, p.stock_quantity, p.cost_price, p.price
FROM products p
WHERE p.business_id = ? AND p.stock_quantity > 0
  AND NOT EXISTS (SELECT 1 FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
                  WHERE oi.product_id = p.product_id AND o.status <> 'Cancelled'
                    AND strftime('%Y-%m', o.order_date) BETWEEN ? AND ?)
ORDER BY p.stock_quantity * COALESCE(p.cost_price, p.price) DESC"""

# One row per order line of the period: what we sold it for and what it cost us (NULL = cost not known)
PROFIT_LINES_SQL = """SELECT p.product_id, p.product_name, c.client_id, c.full_name AS client, c.company_name,
       oi.quantity, oi.quantity * oi.unit_price AS revenue, oi.quantity * p.cost_price AS cost
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
JOIN clients c  ON c.client_id = o.client_id
WHERE c.business_id = ? AND o.status <> 'Cancelled'
  AND strftime('%Y-%m', o.order_date) BETWEEN ? AND ?"""


def number(value):
    return float(value or 0)


def period(conn, biz):
    """(all months with orders, from, to): only YYYY-MM values from the address; default = all months."""
    months_all = [row[0] for row in conn.execute(MONTHS_SQL, (biz,))]
    first, last = request.args.get("from", ""), request.args.get("to", "")
    first = first if MONTH.match(first) else (months_all[0] if months_all else "0000-00")
    last = last if MONTH.match(last) else (months_all[-1] if months_all else "9999-99")
    if first > last:
        first, last = last, first
    return months_all, first, last


def abc_classes(rows, value="revenue"):
    """Rows sorted by value (biggest first) -> dicts with share, running share and class A / B / C.
    A row is A while the running share BEFORE it is under 80 %, so the biggest one is always A."""
    total = sum(number(r[value]) for r in rows)
    result, running = [], 0.0
    for r in rows:
        share = number(r[value]) / total * 100 if total else 0
        before = running
        running += share
        result.append({**dict(r), "share": share, "running": running,
                       "abc": "A" if before < A_UP_TO else "B" if before < B_UP_TO else "C"})
    return result


def summary(rows):
    """For each class: how many rows, what part of the rows and what part of the revenue."""
    out = {}
    for cls in "ABC":
        part = [r for r in rows if r["abc"] == cls]
        out[cls] = {"count": len(part), "rows_share": len(part) / len(rows) * 100 if rows else 0,
                    "revenue": sum(number(r["revenue"]) for r in part),
                    "share": sum(r["share"] for r in part)}
    return out


@bp.route("/reports/abc")
def abc():
    biz = db.business_id()
    with closing(db.connect()) as conn:
        months_all, first, last = period(conn, biz)
        products = abc_classes(conn.execute(PRODUCT_SALES_SQL, (biz, first, last)).fetchall())
        clients = abc_classes(conn.execute(CLIENT_SALES_SQL, (biz, first, last)).fetchall())
        not_sold = conn.execute(NOT_SOLD_SQL, (biz, first, last)).fetchall()
    frozen = sum(r["stock_quantity"] * number(r["cost_price"] or r["price"]) for r in not_sold)
    return render_template("abc.html", months_all=months_all, first=first, last=last,
                           products=products, clients=clients, product_sum=summary(products),
                           client_sum=summary(clients), not_sold=not_sold, frozen=frozen,
                           a_up_to=A_UP_TO, b_up_to=B_UP_TO)


def profit_of(conn, biz, first, last):
    """Profit per product and per client (only lines with a known cost price) + the totals."""
    lines = conn.execute(PROFIT_LINES_SQL, (biz, first, last)).fetchall()
    products, clients = {}, {}
    no_cost = {"revenue": 0.0, "products": set()}
    for line in lines:
        revenue = number(line["revenue"])
        if line["cost"] is None:
            no_cost["revenue"] += revenue
            no_cost["products"].add(line["product_name"])
            continue
        cost = number(line["cost"])
        for key, group, name, extra in ((line["product_id"], products, line["product_name"], None),
                                        (line["client_id"], clients, line["client"], line["company_name"])):
            row = group.setdefault(key, {"name": name, "company": extra, "quantity": 0, "revenue": 0.0, "cost": 0.0})
            row["quantity"] += line["quantity"]
            row["revenue"] += revenue
            row["cost"] += cost
    for group in (products, clients):
        for row in group.values():
            row["profit"] = row["revenue"] - row["cost"]
            row["margin"] = row["profit"] / row["revenue"] * 100 if row["revenue"] else 0
    revenue = sum(r["revenue"] for r in products.values())
    cost = sum(r["cost"] for r in products.values())
    totals = {"revenue": revenue, "cost": cost, "profit": revenue - cost,
              "margin": (revenue - cost) / revenue * 100 if revenue else 0}
    order = lambda group: sorted(group.values(), key=lambda r: (-r["profit"], r["name"]))   # noqa: E731
    return order(products), order(clients), totals, {"revenue": no_cost["revenue"],
                                                      "products": sorted(no_cost["products"])}


@bp.route("/reports/profit")
def profit():
    biz = db.business_id()
    with closing(db.connect()) as conn:
        months_all, first, last = period(conn, biz)
        products, clients, totals, no_cost = profit_of(conn, biz, first, last)
    return render_template("profit.html", months_all=months_all, first=first, last=last, products=products,
                           clients=clients[:10], totals=totals, no_cost=no_cost,
                           top_profit=max((r["profit"] for r in products), default=0) or 1)


# ---------- for the accountant: CSV files and VAT ----------

ORDERS_CSV_SQL = """SELECT o.order_id, o.order_date, c.full_name AS client, c.company_name, c.bin,
       u.full_name AS manager, o.status, o.total_amount,
       (SELECT COALESCE(SUM(p.amount), 0) FROM payments p WHERE p.order_id = o.order_id) AS paid
FROM orders o JOIN clients c ON c.client_id = o.client_id JOIN users u ON u.user_id = o.user_id
WHERE c.business_id = ? AND strftime('%Y-%m', o.order_date) = ?
ORDER BY o.order_date, o.order_id"""

PAYMENTS_CSV_SQL = """SELECT p.payment_id, p.paid_at, p.order_id, c.full_name AS client, c.company_name, p.method,
       p.amount, u.full_name AS recorded_by
FROM payments p JOIN orders o ON o.order_id = p.order_id JOIN clients c ON c.client_id = o.client_id
LEFT JOIN users u ON u.user_id = p.user_id
WHERE c.business_id = ? AND strftime('%Y-%m', p.paid_at) = ?
ORDER BY p.paid_at, p.payment_id"""

KINDS = ("orders", "payments", "debts")


def tr(text):
    try:
        from features.i18n import translate
        return translate(text)
    except ImportError:
        return text


def amount(value):
    """126000 -> '126000,00': Excel with Russian / Kazakh settings reads a comma as the decimal point."""
    return f"{number(value):.2f}".replace(".", ",")


def csv_rows(conn, biz, kind, month):
    """The header and the rows of one file (texts of the chosen language of the site)."""
    if kind == "orders":
        vat = db.is_vat_payer(conn, biz)
        head = ["Order", "Date", "Client", "Company", "BIN / IIN", "Manager", "Status", "Total"] + \
               (["including VAT"] if vat else []) + ["Paid so far", "Still owed"]
        rows = []
        for r in conn.execute(ORDERS_CSV_SQL, (biz, month)).fetchall():
            owed = 0 if r["status"] == "Cancelled" else max(number(r["total_amount"]) - number(r["paid"]), 0)
            rows.append([r["order_id"], str(r["order_date"]), r["client"], r["company_name"] or "", r["bin"] or "",
                         r["manager"], tr(r["status"]), amount(r["total_amount"])] +
                        ([amount(db.vat_in(r["total_amount"]))] if vat else []) + [amount(r["paid"]), amount(owed)])
        return [tr(h) for h in head], rows
    if kind == "payments":
        head = ["Payment", "Date", "Order", "Client", "Company", "Method", "Amount", "Recorded by"]
        rows = [[r["payment_id"], str(r["paid_at"]), r["order_id"], r["client"], r["company_name"] or "",
                 tr(r["method"]), amount(r["amount"]), r["recorded_by"] or ""]
                for r in conn.execute(PAYMENTS_CSV_SQL, (biz, month)).fetchall()]
        return [tr(h) for h in head], rows
    head = ["Client", "Company", "Phone", "Orders", "Owes", "Oldest delivery"]       # debts: today, not a month
    rows = [[d["full_name"], d["company_name"] or "", d["phone"], " ".join(f"№{oid}" for oid in d["order_ids"]),
             amount(d["owed"]), str(d["oldest"])[:10]] for d in db.debts(conn, biz)]
    return [tr(h) for h in head], rows


def csv_text(head, rows):
    """; between the columns and a BOM at the start: Excel opens it in the right columns, with Cyrillic letters."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(head)
    writer.writerows(rows)
    return "﻿" + out.getvalue()


@bp.route("/accounting")
def accounting():
    biz = db.business_id()
    with closing(db.connect()) as conn:
        months = [row[0] for row in conn.execute(MONTHS_SQL, (biz,))]
        month = request.args.get("month", "")
        last_month = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")   # the month to close
        if month not in months:
            month = last_month if last_month in months else (months[-1] if months else date.today().strftime("%Y-%m"))
        counts = {kind: len(csv_rows(conn, biz, kind, month)[1]) for kind in KINDS}
        vat = db.is_vat_payer(conn, biz)
    return render_template("accounting.html", months=months, month=month, counts=counts, vat=vat,
                           vat_rate=db.VAT_RATE, example=db.vat_in(116000))


@bp.route("/accounting/<kind>.csv")
def export(kind):
    if kind not in KINDS:
        abort(404)
    month = request.args.get("month", "")
    if kind != "debts" and not MONTH.match(month):
        abort(404)
    biz = db.business_id()
    with closing(db.connect()) as conn:
        head, rows = csv_rows(conn, biz, kind, month)
    name = f"connecta_{kind}_{month}.csv" if kind != "debts" else f"connecta_debts_{date.today():%Y-%m-%d}.csv"
    return Response(csv_text(head, rows).encode("utf-8"), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


@bp.route("/accounting/vat", methods=["POST"])
def set_vat():
    """The owner (Admin) of the business says if it pays VAT; the invoices show the VAT from now on."""
    login = session.get("login") or {}
    if login.get("role") != "Admin" and not (current_app.config.get("DEMO_MODE") and not login):
        abort(403)
    value = 1 if request.form.get("vat_payer") == "1" else 0
    with closing(db.connect()) as conn:
        conn.execute("UPDATE businesses SET vat_payer = ? WHERE business_id = ?", (value, db.business_id()))
    flash(f"Saved: the business pays VAT {db.VAT_RATE}% – the invoices show it." if value else
          "Saved: the business does not pay VAT – the invoices show no VAT.", "ok")
    return redirect(url_for("analytics.accounting"))

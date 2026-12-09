"""Search everywhere (/search) – one field in the top menu finds clients, orders, tasks and products.

  * Clients:  name, company, phone (spaces do not matter), e-mail.
  * Orders:   the number (5001 or #5001), the client, his company, the manager.
  * Tasks:    what to do, the client, his phone.
  * Products: the name or the barcode.
Only the business chosen at the top (db.business_id()), and only the parts this person may open: a manager does
not see the warehouse, a storekeeper sees only products (the same rules as the menu, features/access.py).
The text always goes into the SQL as a ? parameter (no SQL injection). Deleted clients are not shown.
"""
import re

from flask import Blueprint, render_template, request, session
from markupsafe import Markup, escape

import db
from features import access

bp = Blueprint("search", __name__)
LIMIT = 8                                            # rows shown per part; "Show all" opens the full list

LIKE = "LIKE '%' || ? || '%'"
PARTS = {
    "clients": ("flow.clients",
                f"""SELECT c.client_id, c.full_name, c.company_name, c.phone, c.email, u.full_name AS manager
                    FROM clients c JOIN users u ON u.user_id = c.assigned_user_id
                    WHERE c.business_id = ? AND c.deleted_at IS NULL
                      AND (c.full_name {LIKE} OR c.company_name {LIKE} OR c.phone {LIKE} OR c.email {LIKE})
                    ORDER BY c.full_name"""),
    "orders": ("orders",
               f"""SELECT o.order_id, o.order_date, o.status, o.total_amount, c.full_name AS client,
                          c.company_name, u.full_name AS manager
                   FROM orders o JOIN clients c ON c.client_id = o.client_id JOIN users u ON u.user_id = o.user_id
                   WHERE c.business_id = ?
                     AND (o.order_id = ? OR c.full_name {LIKE} OR c.company_name {LIKE} OR u.full_name {LIKE})
                   ORDER BY o.order_id DESC"""),
    "tasks": ("tasks.tasks_page",
              f"""SELECT t.task_id, t.title, t.due_time, t.status, t.client_id, c.full_name AS client,
                         u.full_name AS manager
                  FROM tasks t JOIN clients c ON c.client_id = t.client_id JOIN users u ON u.user_id = t.user_id
                  WHERE c.business_id = ? AND (t.title {LIKE} OR c.full_name {LIKE} OR c.phone {LIKE})
                  ORDER BY t.status = 'Done', t.due_time"""),
    "products": ("warehouse.dashboard",
                 f"""SELECT product_id, product_name, barcode, price, stock_quantity FROM products
                     WHERE business_id = ? AND (product_name {LIKE} OR barcode {LIKE})
                     ORDER BY product_name"""),
}


def params(part, q):
    """The ? values of one part, in the order of the SQL above."""
    digits = q.replace(" ", "")                      # "+7 701 000 00 01" and "+77010000001" are the same phone
    number = re.sub(r"^#", "", q.strip())
    biz = db.business_id()
    if part == "clients":
        return (biz, q, q, digits, q)
    if part == "orders":
        return (biz, int(number) if number.isdigit() else -1, q, q, q)
    if part == "tasks":
        return (biz, q, q, digits)
    return (biz, q, digits)


def allowed_parts():
    login = session.get("login")
    return [part for part, (endpoint, _) in PARTS.items() if access.can_open(login, endpoint)]


def mark(value, q):
    """The found piece of text in <mark>; everything else escaped (safe for the page)."""
    value = "" if value is None else str(value)
    if not q:
        return escape(value)
    pieces = re.split(f"({re.escape(q)})", value, flags=re.IGNORECASE)
    return Markup("").join(Markup("<mark>{}</mark>").format(p) if i % 2 else escape(p) for i, p in enumerate(pieces))


@bp.app_template_filter("mark")
def mark_filter(value, q):
    return mark(value, q)


@bp.route("/search")
def page():
    q = request.args.get("q", "").strip()[:100]
    parts = allowed_parts()
    found = {}
    if q:
        conn = db.connect()
        for part in parts:
            rows = conn.execute(PARTS[part][1], params(part, q)).fetchall()
            found[part] = {"rows": rows[:LIMIT], "total": len(rows)}
        conn.close()
    return render_template("search.html", q=q, parts=parts, found=found,
                           total=sum(f["total"] for f in found.values()))


@bp.record_once
def open_to_storekeeper(state):
    access.WAREHOUSE_OPEN.add("search.page")         # a storekeeper may search too (he sees only products)

"""Order history and Repeat order – Aslanbek (Application & Development).

Order history (/orders/history):
  - a client sees HIS orders, staff see all orders (and can choose one client);
  - every order shows what was in it ("Roses x2, Gift box x1");
  - "Repeat" copies an order, "Repeat last order" copies the newest order of the client.
Before saving, a check page shows every line: the old price, the price NOW, and if there is enough in stock.
The new order is saved by db.create_order – the same ONE transaction as the New order page:
ORDERS + ORDER_ITEMS (current prices) + stock - quantity + status history. If one step fails
(not enough stock, the client is archived), the database rejects it and NOTHING is saved (ROLLBACK).
Several businesses (Database 2.9): staff see only the orders of the business chosen at the top.
"""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

import db
from features.i18n import translate as tr

bp = Blueprint("reorder", __name__)
NAV = [("reorder.history", "Order history")]

# A logged-in client may use these pages too (only for his own orders – checked below)
try:
    from features import access
    access.CLIENT_OPEN.update({"reorder.history", "reorder.preview", "reorder.repeat", "reorder.repeat_last"})
except ImportError:
    pass

HISTORY_SQL = """SELECT o.order_id, o.order_date, o.delivery_date, o.status, o.total_amount, o.client_id,
       c.full_name AS client, u.full_name AS manager,
       (SELECT group_concat(p.product_name || ' ×' || oi.quantity, ', ')
        FROM order_items oi JOIN products p ON p.product_id = oi.product_id
        WHERE oi.order_id = o.order_id) AS items
FROM orders o
JOIN clients c ON c.client_id = o.client_id
JOIN users u   ON u.user_id = o.user_id"""

LINES_SQL = """SELECT oi.product_id, p.product_name, oi.quantity, oi.unit_price AS old_price,
       p.price AS price_now, p.stock_quantity
FROM order_items oi JOIN products p ON p.product_id = oi.product_id
WHERE oi.order_id = ? ORDER BY oi.order_item_id"""

# The newest order of a client: the latest date, and for the same date the bigger number
LAST_ORDER_SQL = "SELECT order_id FROM orders WHERE client_id = ? ORDER BY order_date DESC, order_id DESC LIMIT 1"


def who():
    return session.get("login") or {}


def my_client_id():
    """The client id of a logged-in client, or None for staff / demo mode."""
    login = who()
    return login.get("id") if login.get("kind") == "client" else None


def staff_id():
    login = who()
    return login.get("id") if login.get("kind") == "user" else None


def load_order(conn, order_id):
    """The order, but a client gets only his own (another client's order = 403, a missing one = 404)."""
    order = conn.execute(HISTORY_SQL + " WHERE o.order_id = ? AND c.business_id = ?",
                         (order_id, db.business_id())).fetchone()
    if order is None:                            # no such order, or an order of another business
        abort(404)
    if my_client_id() is not None and order["client_id"] != my_client_id():
        abort(403)
    return order


def new_dates(order):
    """Today, and the delivery with the same number of days as the old order (8 Oct -> 10 Oct = 2 days)."""
    gap = (date.fromisoformat(order["delivery_date"]) - date.fromisoformat(order["order_date"])).days
    today = date.today()
    return today.isoformat(), (today + timedelta(days=max(gap, 0))).isoformat()


@bp.route("/orders/history")
def history():
    conn = db.connect()
    chosen = my_client_id() or request.args.get("client_id", type=int)
    biz = db.business_id()
    if chosen:
        orders = conn.execute(HISTORY_SQL + " WHERE o.client_id = ? AND c.business_id = ? "
                              "ORDER BY o.order_date DESC, o.order_id DESC", (chosen, biz)).fetchall()
    else:
        orders = conn.execute(HISTORY_SQL + " WHERE c.business_id = ? ORDER BY o.order_date DESC, o.order_id DESC",
                              (biz,)).fetchall()
    clients = [] if my_client_id() else conn.execute(
        "SELECT client_id, full_name FROM clients WHERE business_id = ? ORDER BY full_name", (biz,)).fetchall()
    last = conn.execute(LAST_ORDER_SQL, (chosen,)).fetchone() if chosen else None
    conn.close()
    return render_template("order_history.html", orders=orders, clients=clients, chosen=chosen,
                           last_id=last[0] if last else None, is_client=my_client_id() is not None)


@bp.route("/orders/<int:order_id>/repeat", methods=["GET"])
def preview(order_id):
    """The check page: what will be copied, the price now and the stock now. Nothing is saved yet."""
    conn = db.connect()
    order = load_order(conn, order_id)
    lines = conn.execute(LINES_SQL, (order_id,)).fetchall()
    archived = conn.execute("SELECT deleted_at FROM clients WHERE client_id = ?", (order["client_id"],)).fetchone()[0]
    conn.close()
    order_date, delivery_date = new_dates(order)
    return render_template("order_repeat.html", order=order, lines=lines,
                           total=sum(line["price_now"] * line["quantity"] for line in lines),
                           old_total=sum(line["old_price"] * line["quantity"] for line in lines),
                           short=[line for line in lines if line["quantity"] > line["stock_quantity"]],
                           archived=archived, order_date=order_date, delivery_date=delivery_date)


@bp.route("/orders/<int:order_id>/repeat", methods=["POST"])
def repeat(order_id):
    conn = db.connect()
    order = load_order(conn, order_id)
    manager = conn.execute("SELECT user_id FROM orders WHERE order_id = ?", (order_id,)).fetchone()[0]
    lines = [(line["product_id"], line["quantity"]) for line in conn.execute(LINES_SQL, (order_id,)).fetchall()]
    order_date, delivery_date = new_dates(order)
    # The same manager as the old order; the history says who did it (a staff member, or None = the client himself)
    new_id, failed = db.create_order(conn, order["client_id"], manager, order_date, delivery_date, lines, staff_id())
    conn.close()
    if failed:
        text = str(failed["error"])
        if "stock_quantity" in text:
            reason = "not enough products in stock now (CHECK stock_quantity >= 0)"
        elif "client is deleted" in text:
            reason = "this client is archived, the database does not take new orders for him (TRIGGER)"
        else:
            reason = text
        flash(tr("Order {id} was NOT repeated: {reason}.", id=order_id, reason=tr(reason)) + " "
              + tr("Failed at:") + f" {failed['step']}. " + tr("Nothing was saved (ROLLBACK)."), "error")
        return redirect(url_for("reorder.preview", order_id=order_id))
    flash(tr("Order {id} repeated as new order {new}: the same products at today's prices, "
             "status New, stock updated – one transaction (COMMIT).", id=order_id, new=new_id), "ok")
    return redirect(url_for("order_page", order_id=new_id))


@bp.route("/orders/repeat-last")
def repeat_last():
    """Find the newest order of the client and open its check page."""
    client_id = my_client_id() or request.args.get("client_id", type=int)
    if not client_id:
        flash(tr("Choose a client first."), "error")
        return redirect(url_for("reorder.history"))
    conn = db.connect()
    last = conn.execute(LAST_ORDER_SQL, (client_id,)).fetchone()
    conn.close()
    if last is None:
        flash(tr("This client has no orders yet – there is nothing to repeat."), "error")
        return redirect(url_for("reorder.history", client_id=None if my_client_id() else client_id))
    return redirect(url_for("reorder.preview", order_id=last[0]))


@bp.app_context_processor
def repeat_link():
    """The order page shows "Repeat this order" only when this file is there (repeat_order_url is defined)."""
    return {"repeat_order_url": lambda order_id: url_for("reorder.preview", order_id=order_id)}

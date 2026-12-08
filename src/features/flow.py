"""User flow – Assylbek (Application & Development, Frontend).

Before, a manager often hit a dead end: after "Add client" the site jumped to the Tables page (only the owner
may open it -> "Access denied"), there was no list of clients for a manager, and nothing said what to do next.
Now every step leads to the next one:

  1) Clients (/clients): the clients of the chosen business – search by name, company or phone, how many orders,
     the last order, open tasks. An empty business shows one big button "Add the first client".
  2) Client card (/clients/<id>): everything about one client on one page – contacts, manager, orders, open tasks,
     and the next steps: "New order for this client" (the form opens with the client already chosen),
     "Add a follow-up task" (right on the card), "Order history", WhatsApp.
  3) Add client -> straight to the card of the new client (features/tasks.py).
  4) Order page -> "What next?": a follow-up task, the invoice, the client card, one more order.
  5) Home page -> "Getting started" for a new business: add a client, a product, the first order, a person
     of the team. Every item has its button; a done item gets a tick; when all are done the box disappears.
All lists are only of the business chosen at the top (Database 2.9, db.business_id()).
"""
from flask import Blueprint, abort, current_app, render_template, request, session, url_for

import db

bp = Blueprint("flow", __name__)
NAV = [("flow.clients", "Clients")]

CLIENTS_SQL = """SELECT c.client_id, c.full_name, c.company_name, c.phone, c.email, c.created_at,
       u.full_name AS manager,
       (SELECT COUNT(*) FROM orders o WHERE o.client_id = c.client_id) AS orders,
       (SELECT MAX(o.order_date) FROM orders o WHERE o.client_id = c.client_id) AS last_order,
       (SELECT COALESCE(SUM(o.total_amount), 0) FROM orders o
        WHERE o.client_id = c.client_id AND o.status <> 'Cancelled') AS spent,
       (SELECT COUNT(*) FROM tasks t WHERE t.client_id = c.client_id AND t.status <> 'Done') AS open_tasks
FROM clients c JOIN users u ON u.user_id = c.assigned_user_id
WHERE c.business_id = ? AND c.deleted_at IS NULL"""

SEARCH = " AND (c.full_name LIKE '%' || ? || '%' OR c.company_name LIKE '%' || ? || '%' OR c.phone LIKE '%' || ? || '%')"


def staff():
    login = session.get("login") or {}
    return login.get("kind") != "client"


@bp.route("/clients")
def clients():
    q = request.args.get("q", "").strip()
    sql, params = CLIENTS_SQL, [db.business_id()]
    if q:
        sql += SEARCH
        params += [q, q, q.replace(" ", "")]
    sql += " ORDER BY c.full_name"
    conn = db.connect()
    rows = conn.execute(sql, params).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM clients WHERE business_id = ? AND deleted_at IS NULL",
                         (db.business_id(),)).fetchone()[0]
    conn.close()
    return render_template("clients.html", clients=rows, q=q, total=total,
                           sql=sql.replace("?", str(db.business_id()), 1))


@bp.route("/clients/<int:client_id>")
def client_card(client_id):
    conn = db.connect()
    client = conn.execute("SELECT c.*, u.full_name AS manager, u.email AS manager_email FROM clients c "
                          "JOIN users u ON u.user_id = c.assigned_user_id "
                          "WHERE c.client_id = ? AND c.business_id = ?", (client_id, db.business_id())).fetchone()
    if client is None:
        conn.close()
        abort(404)                                   # no such client, or a client of another business
    orders = conn.execute("SELECT order_id, order_date, delivery_date, status, total_amount FROM orders "
                          "WHERE client_id = ? ORDER BY order_date DESC, order_id DESC", (client_id,)).fetchall()
    tasks = conn.execute("SELECT t.task_id, t.title, t.due_time, t.status, u.full_name AS manager FROM tasks t "
                         "JOIN users u ON u.user_id = t.user_id WHERE t.client_id = ? "
                         "ORDER BY t.status = 'Done', t.due_time", (client_id,)).fetchall()
    managers = conn.execute("SELECT u.user_id, u.full_name FROM users u JOIN business_members m ON m.user_id = u.user_id "
                            "WHERE m.business_id = ? AND m.role IN ('Manager', 'Admin') ORDER BY m.role DESC, u.full_name",
                            (db.business_id(),)).fetchall()
    owed = sum(r["owed"] for r in conn.execute(db.DEBT_ORDERS_SQL, (client_id,)).fetchall())   # client debts
    conn.close()
    spent = sum(o["total_amount"] for o in orders if o["status"] != "Cancelled")
    login = session.get("login") or {}
    return render_template("client_card.html", client=client, orders=orders, tasks=tasks, managers=managers,
                           spent=spent, owed=owed, me=login.get("id") if login.get("kind") == "user" else None,
                           can_task="tasks.new_task" in current_app.view_functions)


def getting_started_items():
    """The 'Getting started' list for the home page, or None when everything is done (or for a client)."""
    login = session.get("login") or {}
    if login.get("kind") == "client":
        return None
    biz = db.business_id()
    conn = db.connect()
    try:
        clients = conn.execute("SELECT COUNT(*) FROM clients WHERE business_id = ?", (biz,)).fetchone()[0]
        products = conn.execute("SELECT COUNT(*) FROM products WHERE business_id = ?", (biz,)).fetchone()[0]
        orders = conn.execute("SELECT COUNT(*) FROM orders o JOIN clients c ON c.client_id = o.client_id "
                              "WHERE c.business_id = ?", (biz,)).fetchone()[0]
        people = conn.execute("SELECT COUNT(*) FROM business_members WHERE business_id = ?", (biz,)).fetchone()[0]
    except Exception:                                # noqa: BLE001 – an old database: no list
        return None
    finally:
        conn.close()
    views = current_app.view_functions
    can = views.__contains__
    items = [("Add the first client", clients > 0, "tasks.new_client" if can("tasks.new_client") else None),
             ("Add products to sell", products > 0, "warehouse.dashboard" if can("warehouse.dashboard") else None),
             ("Create the first order", orders > 0, "new_order"),
             ("Invite a person of your team", people > 1, "accounts.invite" if can("accounts.invite") else None)]
    if all(done for _, done, _ in items):
        return None
    return [{"label": label, "done": done, "url": url_for(endpoint) if endpoint and not done else None,
             "endpoint": endpoint} for label, done, endpoint in items]


@bp.app_context_processor
def flow_helpers():
    """For the templates: the client card link (order page, tasks) and the 'Getting started' list (home page)."""
    return {"client_card_url": lambda client_id: url_for("flow.client_card", client_id=client_id),
            "getting_started": getting_started_items}

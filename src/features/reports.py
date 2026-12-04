"""Sales report, views and indexes – Akezhan (database and orders).

Reports page (/reports), only for the owner (Admin):
  1) totals for the chosen months: revenue, orders, average order, cancelled orders;
  2) sales per MANAGER per MONTH (a table: managers x months) – JOIN orders + users, GROUP BY;
  3) top products and top clients.
Every number comes from a VIEW in connecta_crm.sql (v_sales_by_manager_month, v_product_sales,
v_client_sales): the SELECT is saved in the database once, the page only adds the period (WHERE month ...).
Cancelled orders are not sales, so the views leave them out.

Several businesses (Database 2.9): every view has business_id, the page shows only the chosen business.

Indexes: the page lists the indexes on the foreign keys and shows the query plan of the database
(EXPLAIN QUERY PLAN) with the index ("SEARCH ... USING INDEX") and without it ("SCAN" = read every row).
"""
import re

from flask import Blueprint, render_template, request

import db

bp = Blueprint("reports", __name__)
NAV = [("reports.sales", "Reports")]

# The report shows the money of ALL managers and clients: only the owner (Admin) opens it
try:
    from features import access
    access.MANAGER_CLOSED.add("reports.sales")
except ImportError:
    pass

VIP_FROM = 100000                                    # the VIP line from the SQL page
MONTH = re.compile(r"^\d{4}-\d{2}$")                 # 2026-10; anything else in the address is ignored

# Query plans: with the index, and the same query with NOT INDEXED (the database must read every row)
PLAN_EXAMPLES = [
    ("All orders of one client", "SELECT order_id, order_date, total_amount FROM orders{hint} WHERE client_id = 101"),
    ("Lines of one order", "SELECT product_id, quantity FROM order_items{hint} WHERE order_id = 5001"),
    ("Tasks of one manager", "SELECT task_id, title FROM tasks{hint} WHERE user_id = 2"),
    ("Orders of one month", "SELECT order_id, total_amount FROM orders{hint} WHERE order_date BETWEEN '2026-10-01' AND '2026-10-31'"),
]


def plan(conn, sql):
    """The plan of the database in words, e.g. 'SEARCH orders USING INDEX idx_orders_client (client_id=?)'.
    PostgreSQL (DATABASE_URL set): EXPLAIN gives 'Index Scan using idx_orders_client on orders' or 'Seq Scan on orders'.
    With 4 sample rows PostgreSQL would read the table anyway, so "with the index" turns the full read off
    (enable_seqscan) and "without" turns the indexes off – the same question as NOT INDEXED in SQLite."""
    if not getattr(conn, "is_postgres", False):
        return "; ".join(row["detail"] for row in conn.execute("EXPLAIN QUERY PLAN " + sql))
    no_index = "NOT INDEXED" in sql
    switches = ("enable_indexscan", "enable_bitmapscan", "enable_indexonlyscan") if no_index else ("enable_seqscan",)
    conn.execute("BEGIN")
    for switch in switches:
        conn.execute(f"SET LOCAL {switch} = off")
    lines = [row[0].strip() for row in conn.execute("EXPLAIN (COSTS OFF) " + sql.replace(" NOT INDEXED", ""))]
    conn.execute("ROLLBACK")
    return "; ".join(line.removeprefix("-> ").strip() for line in lines if not line.startswith("Filter"))


def period():
    """The chosen months (from, to). Only YYYY-MM values are used."""
    first, last = request.args.get("from", ""), request.args.get("to", "")
    return (first if MONTH.match(first) else None), (last if MONTH.match(last) else None)


@bp.route("/reports")
def sales():
    conn = db.connect()
    biz = db.business_id()
    months_all = [row[0] for row in conn.execute(
        "SELECT month FROM v_sales_by_manager_month WHERE business_id = ? UNION "
        "SELECT strftime('%Y-%m', o.order_date) FROM orders o JOIN clients c ON c.client_id = o.client_id "
        "WHERE c.business_id = ? ORDER BY 1", (biz, biz))]
    first, last = period()
    first = first or (months_all[0] if months_all else None)
    last = last or (months_all[-1] if months_all else None)
    if first and last and first > last:
        first, last = last, first                    # "from" after "to": swap them
    where, params = "WHERE business_id = ? AND month BETWEEN ? AND ?", (biz, first or "0000-00", last or "9999-99")

    rows = conn.execute(f"SELECT manager, month, orders, revenue FROM v_sales_by_manager_month {where} "
                        f"ORDER BY manager, month", params).fetchall()
    months = sorted({r["month"] for r in rows})
    managers = {}
    for r in rows:                                   # pivot: one line per manager, one column per month
        line = managers.setdefault(r["manager"], {"cells": {}, "orders": 0, "revenue": 0})
        line["cells"][r["month"]] = r
        line["orders"] += r["orders"]
        line["revenue"] += r["revenue"]
    month_totals = {m: sum(r["revenue"] for r in rows if r["month"] == m) for m in months}

    revenue = sum(line["revenue"] for line in managers.values())
    orders = sum(line["orders"] for line in managers.values())
    cancelled = conn.execute("SELECT COUNT(*) FROM orders o JOIN clients c ON c.client_id = o.client_id "
                             "WHERE c.business_id = ? AND o.status = 'Cancelled' "
                             "AND strftime('%Y-%m', o.order_date) BETWEEN ? AND ?", params).fetchone()[0]

    products_sql = (f"SELECT product_name, SUM(quantity) AS quantity, SUM(revenue) AS revenue\n"
                    f"FROM v_product_sales {where}\nGROUP BY product_id, product_name\nORDER BY revenue DESC LIMIT 5;")
    clients_sql = (f"SELECT client, company_name, SUM(orders) AS orders, SUM(revenue) AS revenue,\n"
                   f"       MAX(last_order) AS last_order\nFROM v_client_sales {where}\n"
                   f"GROUP BY client_id, client, company_name\nORDER BY revenue DESC LIMIT 5;")
    products = conn.execute(products_sql, params).fetchall()
    clients = conn.execute(clients_sql, params).fetchall()

    views = conn.execute("SELECT name, sql FROM sqlite_master WHERE type = 'view' ORDER BY name").fetchall()
    indexes = conn.execute("SELECT name, tbl_name, sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL "
                           "ORDER BY tbl_name, name").fetchall()
    plans = [{"title": title, "sql": sql.format(hint=""), "with": plan(conn, sql.format(hint="")),
              "without": plan(conn, sql.format(hint=" NOT INDEXED"))} for title, sql in PLAN_EXAMPLES]
    conn.close()

    shown = lambda sql: (sql.replace("?", str(biz), 1).replace("?", f"'{first}'", 1)
                         .replace("?", f"'{last}'", 1))                            # real values in the SQL box
    return render_template(
        "reports.html", months_all=months_all, first=first, last=last, months=months, managers=managers,
        month_totals=month_totals, revenue=revenue, orders=orders, cancelled=cancelled,
        average=round(revenue / orders) if orders else 0, products=products, clients=clients,
        top_manager=max((line["revenue"] for line in managers.values()), default=0),
        top_product=max((p["revenue"] for p in products), default=0), vip_from=VIP_FROM,
        manager_sql=shown(f"SELECT manager, month, orders, revenue\nFROM v_sales_by_manager_month {where}\n"
                          f"ORDER BY manager, month;"),
        products_sql=shown(products_sql), clients_sql=shown(clients_sql),
        views=views, indexes=indexes, plans=plans)

"""Checks for the sales report, the views and the indexes (Akezhan).
Sample (all October 2026): Dana Manager 3 orders = 191,500; Timur Manager 1 order = 19,000."""
from datetime import date

import db
from conftest import count, sqlite_only


def log_in(client, kind, id_, name, role):
    with client.session_transaction() as s:
        s["login"] = {"kind": kind, "id": id_, "name": name, "role": role}


def page(client, url="/reports"):
    return " ".join(client.get(url).get_data(as_text=True).split())


def run(sql, *params):
    conn = db.connect()
    conn.execute(sql, params)
    conn.close()


def test_views_give_the_same_numbers_as_the_long_join(client):
    conn = db.connect()
    by_view = conn.execute("SELECT manager, SUM(revenue) FROM v_sales_by_manager_month GROUP BY manager "
                           "ORDER BY manager").fetchall()
    by_join = conn.execute("SELECT u.full_name, SUM(o.total_amount) FROM orders o JOIN users u ON u.user_id = o.user_id "
                           "WHERE o.status <> 'Cancelled' GROUP BY u.full_name ORDER BY u.full_name").fetchall()
    assert [tuple(r) for r in by_view] == [tuple(r) for r in by_join] == [("Dana Manager", 191500), ("Timur Manager", 19000)]
    assert [tuple(r) for r in conn.execute("SELECT product_name, quantity FROM v_product_sales ORDER BY product_id")] == \
        [("Roses (pack of 25)", 5), ("Gift box", 1), ("Car oil 5L", 7), ("Coffee beans 1kg", 2)]
    conn.close()


def test_report_totals_and_managers(client):
    html = page(client)
    assert "210,500 ₸" in html and "52,625 ₸" in html                   # revenue and the average of 4 orders
    assert "191,500 ₸" in html and "19,000 ₸" in html and "2026-10" in html


def test_cancelled_orders_are_not_sales(client):
    run("UPDATE orders SET status = 'Cancelled' WHERE order_id = 5003")   # Timur's only order
    html = page(client)
    assert "Timur Manager" not in html.split("Sales per manager")[1].split("Top products")[0]
    assert "191,500 ₸" in html and '<div class="num" data-count="1">1</div><div class="label">Cancelled' in html


def test_period_filter(client):
    conn = db.connect()
    db.create_order(conn, 104, 3, date.today().isoformat(), date.today().isoformat(), [(4, 1)], None)
    conn.close()
    this_month = date.today().strftime("%Y-%m")
    html = page(client)
    assert "2026-10" in html and this_month in html                       # both months in the table
    html = page(client, f"/reports?from={this_month}&to={this_month}")
    assert "9,500 ₸" in html and "191,500 ₸" not in html                  # only the new order of this month
    html = page(client, "/reports?from=2026-10';DROP TABLE orders;--&to=bad")
    assert "210,500 ₸" in html and count("SELECT COUNT(*) FROM orders") == 5   # bad values are ignored


def test_top_products_and_vip_client(client):
    html = page(client)
    products = html.split("Top products")[1].split("SQL used")[0]
    assert products.index("Car oil 5L") < products.index("Roses (pack of 25)") < products.index("Coffee beans")
    clients = html.split("Top clients")[1].split("SQL used")[0]
    assert "Nurlan Auto" in clients and "VIP" in clients                  # 126,000 >= 100,000


@sqlite_only
def test_indexes_and_query_plans(client):
    assert count("SELECT COUNT(*) FROM sqlite_master WHERE type = 'index' AND name LIKE 'idx_%'") == 18     # 12 + 3 for the businesses (2.9) + payments + 2 for suppliers
    conn = db.connect()
    with_index = " ".join(r["detail"] for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM orders WHERE client_id = 101"))
    without = " ".join(r["detail"] for r in conn.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM orders NOT INDEXED WHERE client_id = 101"))
    conn.close()
    assert "USING INDEX idx_orders_client" in with_index and without.startswith("SCAN orders")
    assert "SQL used" not in page(client) and "EXPLAIN" not in page(client)     # the page shows no SQL


def test_plan_uses_the_indexes(client):
    """features/reports.py plan(): every example query uses an index, and with NOT INDEXED it reads the table."""
    from features.reports import PLAN_EXAMPLES, plan
    conn = db.connect()
    for title, sql in PLAN_EXAMPLES:
        with_index, without = plan(conn, sql.format(hint="")), plan(conn, sql.format(hint=" NOT INDEXED"))
        assert "index" in with_index.lower() and "index" not in without.lower(), (title, with_index, without)
    conn.close()


def test_only_the_owner_sees_the_report(client, monkeypatch):
    from app import app as crm_app
    monkeypatch.setitem(crm_app.config, "DEMO_MODE", False)
    assert client.get("/reports").status_code == 302                     # guest: log in first
    for login in [("user", 2, "Dana Manager", "Manager"), ("user", 4, "Erlan Storekeeper", "Warehouse"),
                  ("client", 101, "Aru Flowers", "Client")]:
        log_in(client, *login)
        assert client.get("/reports").status_code == 403, login
        assert 'href="/reports"' not in client.get("/my/orders").get_data(as_text=True)
    log_in(client, "user", 1, "Aida Owner", "Admin")
    assert client.get("/reports").status_code == 200 and 'href="/reports"' in page(client, "/")

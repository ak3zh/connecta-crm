"""Analytics with charts (/analytics, features/dashboard.py)."""
import app as crm
from features import dashboard


def log_in(client, login):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/staff", data={"email": login, "password": "demo1234"})


def text(response):
    return response.get_data(as_text=True)


def test_owner_sees_all_charts(client):
    log_in(client, "owner@example.kz")
    page = text(client.get("/analytics"))
    for words in ("Revenue by month", "New clients by month", "Orders by day of the week", "Top 5 products by revenue",
                  "How clients pay", "New and returning buyers", "Average check", "Show as a table"):
        assert words in page, words
    assert page.count('class="viz-svg"') == 6                       # 3 charts, each as a line and as columns
    assert page.count('viewBox="0 0 360 210"') == 4 and page.count('viewBox="0 0 640 220"') == 2   # sizes not overwritten
    assert page.count('class="viz-pie-svg"') == 3                   # top products, payments, buyers as a pie
    assert page.count('class="viz-switch"') == 6                    # a chart type switch on every chart
    assert 'class="viz-line"' in page and 'class="viz-bar"' in page and 'class="viz-split"' in page


def test_chart_type_switch(client):
    log_in(client, "owner@example.kz")
    page = text(client.get("/analytics"))
    # the first view of every chart is shown, the others wait hidden until the switch picks them
    assert '<div class="viz-view" data-chart="revenue" data-view="line">' in page
    assert '<div class="viz-view" data-chart="revenue" data-view="columns" hidden>' in page
    assert '<div class="viz-view" data-chart="pay" data-view="pie" hidden>' in page
    assert 'data-view="pie" aria-pressed="false">Pie</button>' in page
    client.get("/?lang=ru")
    page = text(client.get("/analytics"))
    assert ">Линия</button>" in page and ">Столбцы</button>" in page and ">Круговая</button>" in page


def test_analytics_is_in_the_top_menu(client):
    log_in(client, "owner@example.kz")
    home = text(client.get("/"))
    menu = home[home.index('id="nav-links"'):home.index('class="nav-more"')]       # the row before the Team menu
    assert 'href="/analytics"' in menu
    team = home[home.index('class="nav-menu"'):home.index('class="nav-right"')]
    assert 'href="/analytics"' not in team                                         # not twice


def test_revenue_tile_is_the_sum_of_not_cancelled_orders(client):
    log_in(client, "owner@example.kz")
    page = text(client.get("/analytics?months=12"))
    last = crm_last_month()
    months = set(dashboard.months_back(last, 12))
    total = sum(r[1] for r in rows("SELECT o.order_date, o.total_amount FROM orders o JOIN clients c ON c.client_id = o.client_id "
                                   "WHERE c.business_id = 1 AND o.status <> 'Cancelled'") if str(r[0])[:7] in months)
    assert f"{total:,.0f} ₸" in page


def test_period_choice_and_wrong_value(client):
    log_in(client, "owner@example.kz")
    assert 'href="/analytics?months=6" class="active"' in text(client.get("/analytics?months=6"))
    assert 'href="/analytics?months=3" class="active"' in text(client.get("/analytics?months=99"))   # unknown -> 3


def test_only_the_owner_opens_it(client):
    log_in(client, "dana@example.kz")                                # a manager
    assert client.get("/analytics").status_code in (302, 403)
    assert "/analytics" not in text(client.get("/"))                # no link for him


def test_in_russian_and_kazakh(client):
    log_in(client, "owner@example.kz")
    client.get("/?lang=ru")
    page = text(client.get("/analytics"))
    assert "Выручка по месяцам" in page and "Как платят клиенты" in page and "Средний чек" in page
    client.get("/?lang=kk")
    assert "Айлар бойынша түсім" in text(client.get("/analytics"))


def test_helpers():
    assert dashboard.months_back("2026-02", 3) == ["2025-12", "2026-01", "2026-02"]
    assert dashboard.nice_max(0) == 1 and dashboard.nice_max(730) == 800 and dashboard.nice_max(180) == 200 and dashboard.nice_max(27) == 30
    assert dashboard.change(120, 100) == 20 and dashboard.change(5, 0) is None
    parts = dashboard.split([("Cash", 30), ("Kaspi", 0), ("Bank", 70)])
    assert [p["name"] for p in parts] == ["Cash", "Bank"] and round(parts[1]["share"]) == 70
    assert [p["slot"] for p in parts] == [1, 3]                       # the colour follows the method, not its place
    ring = dashboard.pie(parts)
    assert len(ring["slices"]) == 2 and " 0 1 1 " in ring["slices"][1]["path"]    # 70 %: the big arc
    whole = dashboard.pie(dashboard.split([("Cash", 5)]))
    assert whole["slices"][0]["path"].count("A") == 4                # one part: a full ring, not an empty arc


# ----- small helpers -----
def rows(sql):
    import db
    conn = db.connect()
    out = conn.execute(sql).fetchall()
    conn.close()
    return out


def crm_last_month():
    return max(str(r[0])[:7] for r in rows("SELECT o.order_date FROM orders o JOIN clients c ON c.client_id = o.client_id "
                                           "WHERE c.business_id = 1"))

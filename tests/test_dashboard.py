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
    assert page.count('class="viz-svg"') == 3                       # line + 2 column charts
    assert page.count('viewBox="0 0 360 210"') == 2 and 'viewBox="0 0 640 220"' in page   # the sizes are not overwritten
    assert 'class="viz-line"' in page and 'class="viz-bar"' in page and 'class="viz-split"' in page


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

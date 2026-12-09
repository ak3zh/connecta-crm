"""Analytics (/analytics) – charts about sales, clients, products and payments of the chosen business.

For the last 3, 6 or 12 months (the newest month = the month of the newest order):
  * 4 numbers: revenue, orders, average check, new clients – and the change against the months before;
  * Revenue by month, New clients by month, Orders by day of the week: line or columns (the user picks);
  * Top 5 products by revenue, How clients pay, New and returning buyers: bars or a pie (the user picks).
Every way a chart can be drawn is made here; static/app.js shows the one picked and remembers the choice.
Cancelled orders are not sales and are left out. Only the owner (Admin): it is the money of the whole business.
The numbers are added up in Python from plain SELECTs, so the page works the same on SQLite and PostgreSQL.
The charts are SVG drawn on the server (no JavaScript library, works without internet); static/app.js only
adds the hover readout. Every chart also has a table view (the same numbers as text).
"""
import math
from datetime import date

from flask import Blueprint, render_template, request

import db
from features import access
from features.i18n import current, translate as tr

bp = Blueprint("dashboard", __name__)          # the link is in the top menu (MAIN in templates/base.html)
access.MANAGER_CLOSED.add("dashboard.page")          # money of the whole business: only the owner (Admin)

PERIODS = (3, 6, 12)
METHODS = ["Cash", "Kaspi", "Bank transfer", "Paid button"]      # the CHECK of PAYMENTS.method, in this order
MONTHS = {"en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec",
          "ru": "янв фев мар апр май июн июл авг сен окт ноя дек",
          "kk": "қаң ақп нау сәу мам мау шіл там қыр қаз қар жел"}
DAYS = {"en": "Mon Tue Wed Thu Fri Sat Sun", "ru": "Пн Вт Ср Чт Пт Сб Вс", "kk": "Дс Сс Ср Бс Жм Сб Жс"}

# The size of every SVG chart (viewBox units; the picture stretches to the width of its card)
W, H, LEFT, RIGHT, TOP, BOTTOM = 640, 220, 52, 20, 14, 26


def month_of(value):
    return str(value)[:7]                            # '2026-10-05' or date(2026, 10, 5) -> '2026-10'


def months_back(last, n):
    """The n months that end with `last` ('2026-12'), oldest first."""
    year, month = int(last[:4]), int(last[5:7])
    out = []
    for _ in range(n):
        out.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return out[::-1]


def month_name(key, with_year=False):
    name = MONTHS.get(current(), MONTHS["en"]).split()[int(key[5:7]) - 1]
    return f"{name} {key[:4]}" if with_year else name


def nice_step(value):
    """A round step just above the value: 1, 2, 5 × 10^k (at least 1, so counts get whole ticks)."""
    if value <= 1:
        return 1
    power = 10 ** (len(str(int(value))) - 1)
    for k in (1, 2, 5, 10):
        if value <= k * power:
            return k * power
    return 10 * power


def nice_max(value):
    """The top of the axis: whole round steps (at most 4) just above the biggest value."""
    step = nice_step(value / 4)
    return step * max(1, -(-value // step))


def compact(value):
    """Axis ticks: 0 / 500 / 15 тыс. / 1,5 млн (one style per axis)."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}".rstrip("0").rstrip(".") + " " + tr("M")
    if value >= 10_000:
        return f"{value / 1000:.0f} " + tr("K")
    return f"{value:,.0f}"


def axis(top_value, height, money=False):
    """Round steps from 0 to the top of the axis: (y, label) for the hairlines."""
    step = nice_step(top_value / 4)
    steps = int(max(1, -(-top_value // step)))
    top = step * steps
    plot = height - TOP - BOTTOM
    return top, [(TOP + plot * (1 - i / steps), compact(step * i) if money else f"{step * i:g}") for i in range(steps + 1)]


def line_chart(labels, values, details, w=W, h=H, money=True, left=LEFT):
    """One 2px line with a light area under it, a dot on every point, the last value labelled."""
    top, ticks = axis(max(values or [0]), h, money=money)
    n = len(values)
    plot_w, plot_h = w - left - RIGHT, h - TOP - BOTTOM
    step = plot_w / max(n - 1, 1)
    points = [(left + (i * step if n > 1 else plot_w / 2), TOP + plot_h * (1 - v / top)) for i, v in enumerate(values)]
    line = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points))
    base = TOP + plot_h
    area = f"{line} L{points[-1][0]:.1f},{base} L{points[0][0]:.1f},{base} Z" if points else ""
    band = step if n > 1 else plot_w
    hits = [{"x": max(left, x - band / 2), "w": band, "cx": x, "cy": y, "label": labels[i], "value": details[i][0],
             "extra": details[i][1]} for i, (x, y) in enumerate(points)]
    return {"w": w, "h": h, "left": left, "line": line, "area": area, "points": points, "ticks": ticks, "base": base, "hits": hits,
            "labels": [(x, labels[i]) for i, (x, _) in enumerate(points)], "end": points[-1] if points else None}


def column_chart(labels, values, details, w=360, h=210, money=False, left=36):
    """Columns: at most 24px wide, 4px round top, square on the baseline; an empty month draws nothing.
    A half-width card gets a narrower picture (w), so its text is not shrunk."""
    top, ticks = axis(max(values or [0]), h, money=money)
    n = max(len(values), 1)
    plot_w, plot_h = w - left - RIGHT, h - TOP - BOTTOM
    band = plot_w / n
    width = min(24, band * 0.6)
    base = TOP + plot_h
    bars = []
    for i, v in enumerate(values):
        x = left + band * i + (band - width) / 2
        bar_h = plot_h * v / top
        y = base - bar_h
        r = min(4, bar_h, width / 2)
        path = (f"M{x:.1f},{base} V{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} H{x + width - r:.1f} "
                f"Q{x + width:.1f},{y:.1f} {x + width:.1f},{y + r:.1f} V{base} Z") if v else ""
        bars.append({"path": path, "cx": x + width / 2, "hx": left + band * i, "hw": band, "label": labels[i],
                     "value": details[i][0], "extra": details[i][1], "top": y})
    best = max(range(len(values)), key=lambda i: values[i]) if values and max(values) else None
    return {"w": w, "h": h, "left": left, "bars": bars, "ticks": ticks, "base": base, "best": best}


def split(parts, fmt=str):
    """A whole split into parts: [(name, value)] -> name, value, share %, slot (colour 1..5), extra (the value as
    text, for the readout); empty parts dropped. The slot follows the part, not its size: the colours do not jump."""
    total = sum(v for _, v in parts)
    return [{"name": name, "value": v, "share": 100 * v / total, "slot": i + 1, "extra": fmt(v)}
            for i, (name, v) in enumerate(parts) if v] if total else []


def pie(parts, size=180):
    """A pie with a hole (a ring): one slice per part, the biggest first from 12 o'clock, clockwise.
    The slices are split by a 2px gap in the colour of the card (the stroke, in CSS)."""
    c, outer = size / 2, size / 2 - 2
    inner = outer * 0.58
    if len(parts) == 1:                               # one part = the whole ring (an arc cannot go all the way round)
        ring = (f"M{c - outer},{c} A{outer},{outer} 0 1 1 {c + outer},{c} A{outer},{outer} 0 1 1 {c - outer},{c} Z "
                f"M{c - inner},{c} A{inner},{inner} 0 1 0 {c + inner},{c} A{inner},{inner} 0 1 0 {c - inner},{c} Z")
        return {"size": size, "c": c, "slices": [dict(parts[0], path=ring)]}
    slices, start = [], -math.pi / 2
    for p in parts:
        end = start + 2 * math.pi * p["share"] / 100
        big = 1 if end - start > math.pi else 0
        at = lambda r, a: f"{c + r * math.cos(a):.2f},{c + r * math.sin(a):.2f}"
        path = (f"M{at(outer, start)} A{outer},{outer} 0 {big} 1 {at(outer, end)} "
                f"L{at(inner, end)} A{inner},{inner} 0 {big} 0 {at(inner, start)} Z")
        slices.append(dict(p, path=path))
        start = end
    return {"size": size, "c": c, "slices": slices}


def change(now, before):
    """+12 % against the months before; None when there is nothing to compare with."""
    return None if not before else round(100 * (now - before) / before)


@bp.app_template_filter("compact_money")
def compact_money(value):
    """The total in the middle of a pie: 12.4 млн ₸ / 957 тыс. ₸ / 8,500 ₸."""
    return compact(float(value)) + " ₸"


@bp.route("/analytics")
def page():
    months = request.args.get("months", "3")
    n = int(months) if months.isdigit() and int(months) in PERIODS else 3     # 3: the change against 3 months before
    biz = db.business_id()
    conn = db.connect()
    orders = conn.execute("SELECT o.order_id, o.order_date, o.status, o.total_amount, o.client_id FROM orders o "
                          "JOIN clients c ON c.client_id = o.client_id WHERE c.business_id = ?", (biz,)).fetchall()
    clients = conn.execute("SELECT client_id, created_at FROM clients WHERE business_id = ?", (biz,)).fetchall()
    payments = conn.execute("SELECT p.paid_at, p.method, p.amount FROM payments p JOIN orders o ON o.order_id = p.order_id "
                            "JOIN clients c ON c.client_id = o.client_id WHERE c.business_id = ?", (biz,)).fetchall()
    lines = conn.execute("SELECT p.product_name, oi.quantity, oi.unit_price, o.order_date, o.status FROM order_items oi "
                         "JOIN orders o ON o.order_id = oi.order_id JOIN products p ON p.product_id = oi.product_id "
                         "JOIN clients c ON c.client_id = o.client_id WHERE c.business_id = ?", (biz,)).fetchall()
    conn.close()

    sales = [o for o in orders if o["status"] != "Cancelled"]
    last = max((month_of(o["order_date"]) for o in orders), default=date.today().strftime("%Y-%m"))
    period = months_back(last, n)
    before = months_back(period[0], n + 1)[:-1]       # the n months just before the period
    inside, earlier = set(period), set(before)

    revenue = {m: 0 for m in period}
    count = {m: 0 for m in period}
    for o in sales:
        m = month_of(o["order_date"])
        if m in revenue:
            revenue[m] += float(o["total_amount"])
            count[m] += 1
    new = {m: 0 for m in period}
    for c in clients:
        if month_of(c["created_at"]) in new:
            new[month_of(c["created_at"])] += 1

    def totals(keep):
        rows = [o for o in sales if month_of(o["order_date"]) in keep]
        money = sum(float(o["total_amount"]) for o in rows)   # float: PostgreSQL gives Decimal
        return money, len(rows), money / len(rows) if rows else 0, sum(1 for c in clients if month_of(c["created_at"]) in keep)

    now, prev = totals(inside), totals(earlier)
    tiles = [{"label": "Revenue", "value": now[0], "money": True, "change": change(now[0], prev[0])},
             {"label": "Orders", "value": now[1], "money": False, "change": change(now[1], prev[1])},
             {"label": "Average check", "value": now[2], "money": True, "change": change(now[2], prev[2])},
             {"label": "New clients", "value": now[3], "money": False, "change": change(now[3], prev[3])}]

    short = [month_name(m) for m in period]
    full = [month_name(m, with_year=True) for m in period]
    money_fmt = lambda v: f"{v:,.0f} ₸"
    def named(chart):                                 # the readout says the month with the year
        for mark, name in zip(chart.get("hits") or chart.get("bars"), full):
            mark["label"] = name
        return chart

    money_values = [revenue[m] for m in period]
    money_details = [(money_fmt(revenue[m]), tr("orders: {n}", n=count[m])) for m in period]
    revenue_line = named(line_chart(short, money_values, money_details))
    revenue_columns = named(column_chart(short, money_values, money_details, w=W, h=H, money=True, left=LEFT))
    new_values = [new[m] for m in period]
    new_details = [(str(new[m]), tr("new clients")) for m in period]
    clients_columns = named(column_chart(short, new_values, new_details))
    clients_line = named(line_chart(short, new_values, new_details, w=360, h=210, money=False, left=36))

    products = {}
    for row in lines:
        if row["status"] != "Cancelled" and month_of(row["order_date"]) in inside:
            products[row["product_name"]] = products.get(row["product_name"], 0) + float(row["quantity"] * row["unit_price"])
    top = sorted(products.items(), key=lambda kv: -kv[1])[:5]
    top_max = top[0][1] if top else 1
    top_pie = pie(split(top, money_fmt)) if top else None

    paid = {m: 0 for m in METHODS}
    for p in payments:
        if month_of(p["paid_at"]) in inside and p["method"] in paid:
            paid[p["method"]] += float(p["amount"])
    names = {"Paid button": tr("Method not given (the Paid button)")}   # the Paid status was set without a method
    pay_split = split([(names.get(m, tr(m)), paid[m]) for m in METHODS], money_fmt)

    first_month = {}                                  # the month of the first (not cancelled) order of every client
    for o in sales:
        m = month_of(o["order_date"])
        first_month[o["client_id"]] = min(first_month.get(o["client_id"], m), m)
    buyers = {o["client_id"] for o in sales if month_of(o["order_date"]) in inside}
    newcomers = sum(1 for c in buyers if first_month[c] in inside)
    buyer_split = split([(tr("First order in this period"), newcomers), (tr("Bought before too"), len(buyers) - newcomers)],
                        lambda v: tr("clients: {n}", n=v))

    by_day = [0] * 7
    for o in sales:
        if month_of(o["order_date"]) in inside:
            by_day[date.fromisoformat(str(o["order_date"])[:10]).weekday()] += 1
    days = DAYS.get(current(), DAYS["en"]).split()
    day_details = [(str(v), tr("orders")) for v in by_day]
    days_columns = column_chart(days, by_day, day_details)
    days_line = line_chart(days, by_day, day_details, w=360, h=210, money=False, left=36)

    return render_template("dashboard.html", n=n, periods=PERIODS, first_name=full[0], last_name=full[-1], tiles=tiles,
                           revenue_line=revenue_line, revenue_columns=revenue_columns,
                           clients_columns=clients_columns, clients_line=clients_line,
                           days_columns=days_columns, days_line=days_line,
                           top=top, top_max=top_max, top_pie=top_pie, pay_split=pay_split, buyer_split=buyer_split,
                           pay_pie=pie(pay_split) if pay_split else None,
                           buyer_pie=pie(buyer_split) if buyer_split else None, pay_total=sum(paid.values()),
                           buyers=len(buyers), table=[(full[i], revenue[m], count[m], new[m]) for i, m in enumerate(period)],
                           by_day=list(zip(days, by_day)), LEFT=LEFT, RIGHT=RIGHT)

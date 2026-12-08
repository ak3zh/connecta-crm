"""Draw the 3 diagrams for docs/: ER diagram (database 3.0), use-case diagram, architecture. Output: SVG files."""
import sys
from html import escape

OUT = sys.argv[1]
FONT = 'font-family="Arial, Helvetica, sans-serif"'


SIZES = {}


def svg(w, h, body, name=None):
    S = max(w, h)
    SIZES[name] = (int(w), int(h), int(S))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}" {FONT}>'
            f'<rect width="{S}" height="{S}" fill="#fff"/><g transform="translate({(S - w) / 2},{(S - h) / 2})">'
            '<defs>'
            '<marker id="one" viewBox="0 0 20 20" refX="10" refY="10" markerWidth="22" markerHeight="22" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M10,0 L10,20 M16,0 L16,20" stroke="#333" stroke-width="3"/></marker>'
            '<marker id="many" viewBox="0 0 26 26" refX="26" refY="13" markerWidth="28" markerHeight="28" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,13 L26,1 M0,13 L26,13 M0,13 L26,25" '
            'stroke="#333" stroke-width="3" fill="none"/></marker>'
            '<marker id="arrow" viewBox="0 0 20 20" refX="18" refY="10" markerWidth="22" markerHeight="22" '
            'markerUnits="userSpaceOnUse" orient="auto"><path d="M0,2 L18,10 L0,18 z" fill="#333"/></marker>'
            '</defs>'
            f'<rect width="{w}" height="{h}" fill="#fff"/>{body}</g></svg>')


def text(x, y, s, size=28, anchor="middle", weight="normal", fill="#111", italic=False):
    style = ' font-style="italic"' if italic else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" '
            f'fill="{fill}"{style}>{escape(s)}</text>')


# ------------------------------------------------------------------ ER diagram
TABLES = {
    "BUSINESSES": ["_business_id (PK)", "name", "created_at", "vat_payer"],
    "BUSINESS_MEMBERS": ["_business_id (PK, FK)", "_user_id (PK, FK)", "role"],
    "USERS": ["_user_id (PK)", "full_name", "email", "phone", "role", "password_hash", "email_confirmed_at"],
    "PASSWORD_RESETS": ["_reset_id (PK)", "user_id (FK)", "token_hash", "created_at", "expires_at", "used_at"],
    "PRODUCTS": ["_product_id (PK)", "business_id (FK)", "supplier_id (FK)", "product_name", "price", "cost_price",
                 "stock_quantity", "barcode"],
    "SUPPLIERS": ["_supplier_id (PK)", "business_id (FK)", "name", "phone", "lead_days"],
    "CLIENTS": ["_client_id (PK)", "business_id (FK)", "assigned_user_id (FK)", "full_name", "company_name",
                "bin", "phone", "email", "password_hash", "created_at", "deleted_at"],
    "TASKS": ["_task_id (PK)", "client_id (FK)", "user_id (FK)", "title", "due_time", "status"],
    "TASK_DEPENDENCIES": ["_task_id (PK, FK)", "_depends_on_task_id (PK, FK)"],
    "ORDER_ITEMS": ["_order_item_id (PK)", "order_id (FK)", "product_id (FK)", "quantity", "unit_price"],
    "ORDERS": ["_order_id (PK)", "client_id (FK)", "user_id (FK)", "order_date", "delivery_date", "status",
               "total_amount"],
    "ORDER_STATUS_HISTORY": ["_history_id (PK)", "order_id (FK)", "changed_by (FK)", "old_status", "new_status",
                             "changed_at"],
    "PAYMENTS": ["_payment_id (PK)", "order_id (FK)", "user_id (FK)", "amount", "paid_at", "method"],
    "ACCOUNT_TOKENS": ["_token_id (PK)", "kind", "account_id", "purpose", "email", "token_hash", "expires_at",
                       "used_at"],
    "AUDIT_LOG": ["_log_id (PK)", "created_at", "actor_role", "actor_id", "action", "result", "category"],
    "ACCOUNT_ARCHIVE": ["_kind (PK)", "_account_id (PK)", "version", "deleted_at", "deleted_by", "reason"],
}
GRID = [["BUSINESSES", "BUSINESS_MEMBERS", "USERS", "PASSWORD_RESETS"],
        ["PRODUCTS", "CLIENTS", "TASKS", "TASK_DEPENDENCIES"],
        ["ORDER_ITEMS", "ORDERS", "ORDER_STATUS_HISTORY", "ACCOUNT_TOKENS"],
        ["SUPPLIERS", "ACCOUNT_ARCHIVE", "PAYMENTS", "AUDIT_LOG"]]
BW, HEAD, ROW, GAPX, GAPY, MX, MY = 560, 58, 44, 230, 170, 120, 150


def er_diagram():
    heights = {n: HEAD + ROW * len(r) + 14 for n, r in TABLES.items()}
    row_h = [max(heights[n] for n in row if n) for row in GRID]
    pos, y = {}, MY
    for r, row in enumerate(GRID):
        for c, name in enumerate(row):
            if name:
                pos[name] = (MX + c * (BW + GAPX), y, BW, heights[name])
        y += row_h[r] + GAPY
    W, H = MX * 2 + 4 * BW + 3 * GAPX, y - GAPY + MY + 60

    def side(name, where, k=0.5):
        x, y, w, h = pos[name]
        return {"top": (x + w * k, y), "bottom": (x + w * k, y + h),
                "left": (x, y + h * k), "right": (x + w, y + h * k)}[where]

    def gap_x(after_col):                     # x in the middle of the gap after column c
        return MX + (after_col + 1) * (BW + GAPX) - GAPX / 2

    # (parent end, child end, extra points between): line drawn from the child ("many") to the parent ("one")
    links = [
        (side("BUSINESSES", "right", .45), side("BUSINESS_MEMBERS", "left", .45), []),
        (side("USERS", "left", .55), side("BUSINESS_MEMBERS", "right", .55), []),
        (side("USERS", "right", .45), side("PASSWORD_RESETS", "left", .3), []),
        (side("BUSINESSES", "bottom", .5), side("PRODUCTS", "top", .5), []),
        (side("BUSINESSES", "bottom", .85), side("CLIENTS", "top", .2), [(MX + BW * .85, None)]),
        (side("USERS", "bottom", .12), side("CLIENTS", "top", .8), "users-clients"),
        (side("USERS", "bottom", .6), side("TASKS", "top", .6), []),
        (side("CLIENTS", "right", .25), side("TASKS", "left", .3), []),
        (side("TASKS", "right", .3), side("TASK_DEPENDENCIES", "left", .35), []),
        (side("TASKS", "right", .6), side("TASK_DEPENDENCIES", "left", .7), []),
        (side("CLIENTS", "bottom", .5), side("ORDERS", "top", .5), []),
        (side("USERS", "bottom", .3), side("ORDERS", "top", .85), "users-orders"),
        (side("ORDERS", "left", .4), side("ORDER_ITEMS", "left" if False else "right", .4), []),
        (side("PRODUCTS", "bottom", .5), side("ORDER_ITEMS", "top", .5), []),
        (side("ORDERS", "right", .5), side("ORDER_STATUS_HISTORY", "left", .3), []),
        (side("USERS", "right", .8), side("ORDER_STATUS_HISTORY", "right", .5), "users-history"),
        (side("ORDERS", "bottom", .85), side("PAYMENTS", "top", .3), "orders-payments"),
        (side("BUSINESSES", "left", .5), side("SUPPLIERS", "left", .7), "lane-50"),     # along the left edge
        (side("SUPPLIERS", "left", .3), side("PRODUCTS", "left", .5), "lane-85"),
    ]
    body = []
    for parent, child, via in links:
        pts = [child]
        if via == "users-clients":
            pts += [(child[0], parent[1] + GAPY / 2 - 25), (parent[0], parent[1] + GAPY / 2 - 25)]
        elif via == "users-orders":           # go down the free gap between CLIENTS and TASKS
            gx = gap_x(1)
            pts += [(child[0], child[1] - GAPY / 2), (gx, child[1] - GAPY / 2), (gx, parent[1] + GAPY / 2 + 25),
                    (parent[0], parent[1] + GAPY / 2 + 25)]
        elif via == "users-history":          # around the right side of TASKS
            gx = gap_x(2)
            pts += [(child[0] + 40, child[1]), (gx + 40, child[1]), (gx + 40, parent[1]), ]
            pts = [child, (gx + 40, child[1]), (gx + 40, parent[1])]
        elif via == "orders-payments":        # down into the gap, then right to PAYMENTS
            pts += [(child[0], parent[1] + GAPY / 2), (parent[0], parent[1] + GAPY / 2)]
        elif isinstance(via, str) and via.startswith("lane-"):  # out to the left margin, along it, back in
            lx = int(via.split("-")[1])
            pts += [(lx, child[1]), (lx, parent[1])]
        elif via:
            pass
        pts.append(parent)
        pts.reverse()
        d = "M" + " L".join(f"{x:.0f},{y:.0f}" for x, y in pts)
        body.append(f'<path d="{d}" fill="none" stroke="#333" stroke-width="3" '
                    f'marker-start="url(#one)" marker-end="url(#many)"/>')
    for name, (x, y, w, h) in pos.items():
        body.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#fff" stroke="#333" stroke-width="3"/>')
        body.append(f'<rect x="{x + 3}" y="{y + 3}" width="{w - 6}" height="{HEAD - 3}" fill="#dde6e3"/>')
        body.append(text(x + w / 2, y + 40, name, 28, weight="bold"))
        for i, col in enumerate(TABLES[name]):
            ty = y + HEAD + ROW * i + 32
            if col.startswith("_"):
                key, rest = col[1:].split(" ", 1)
                body.append(f'<text x="{x + 18}" y="{ty}" font-size="26" fill="#111"><tspan text-decoration="underline">'
                            f'{key}</tspan> {escape(rest)}</text>')
            else:
                body.append(f'<text x="{x + 18}" y="{ty}" font-size="26" fill="#111">{escape(col)}</text>')
    body.append(text(W / 2, 70, "Connecta CRM – ER diagram (database version 3.0, 16 tables)", 40, weight="bold"))
    x, y, w, h = pos["ACCOUNT_TOKENS"]
    body.append(text(x, y + h + 40, "no FOREIGN KEY: kind + account_id", 24, "start", fill="#555", italic=True))
    body.append(text(x, y + h + 70, "point to USERS or CLIENTS", 24, "start", fill="#555", italic=True))
    x, y, w, h = pos["AUDIT_LOG"]
    body.append(text(x, y + h + 40, "no FOREIGN KEY on purpose: the history", 24, "start", fill="#555", italic=True))
    body.append(text(x, y + h + 70, "stays after a client or user is deleted", 24, "start", fill="#555", italic=True))
    x, y, w, h = pos["PAYMENTS"]
    body.append(text(x, y + h + 40, "user_id → USERS (who recorded it);", 24, "start", fill="#555", italic=True))
    body.append(text(x, y + h + 70, "owed = total_amount − SUM(amount)", 24, "start", fill="#555", italic=True))
    x, y, w, h = pos["SUPPLIERS"]
    body.append(text(x, y + h + 40, "a product gets a supplier only of its", 24, "start", fill="#555", italic=True))
    body.append(text(x, y + h + 70, "own business (TRIGGER)", 24, "start", fill="#555", italic=True))
    lx, ly = MX + BW + GAPX, pos["ACCOUNT_ARCHIVE"][1] + pos["ACCOUNT_ARCHIVE"][3] + 50
    body.append(text(lx, ly, "How to read the lines:", 26, "start", weight="bold"))
    body.append(f'<path d="M{lx + 20},{ly + 50} L{lx + 220},{ly + 50}" stroke="#333" stroke-width="3" '
                f'marker-start="url(#one)" marker-end="url(#many)"/>')
    body.append(text(lx + 250, ly + 58, "one (PK)  →  many (FK)", 26, "start"))
    body.append(text(lx, ly + 110, "PK = primary key (underlined), FK = foreign key", 26, "start"))
    return svg(W, H, "".join(body), "er_diagram")


# ------------------------------------------------------------------ use-case diagram
def actor(x, y, name):
    return (f'<circle cx="{x}" cy="{y}" r="26" fill="#fff" stroke="#333" stroke-width="3"/>'
            f'<path d="M{x},{y + 26} L{x},{y + 110} M{x - 50},{y + 56} L{x + 50},{y + 56} '
            f'M{x},{y + 110} L{x - 40},{y + 175} M{x},{y + 110} L{x + 40},{y + 175}" stroke="#333" stroke-width="3" fill="none"/>'
            + text(x, y + 215, name, 28, weight="bold"))


def use_case_diagram():
    W, H = 2400, 1700
    bx, by, bw, bh = 520, 110, 1360, 1540
    cases = ["Log in / change password", "Create an order", "Change order status",
             "Search and manage clients", "Plan and close tasks", "Download an invoice (Word / txt)",
             "Manage products, suppliers, what to buy", "Find a product by barcode",
             "See reports: sales, ABC, profit, CSV",
             "Manage businesses and invite people", "See the audit log and bans", "Make and restore backups",
             "Sign up and confirm e-mail", "See my orders"]
    cy = {c: by + 110 + i * 103 for i, c in enumerate(cases)}
    cx = bx + bw / 2
    actors = {"Manager": (250, 330), "Owner (Admin)": (250, 1080), "Warehouse worker": (2150, 560),
              "Client": (2150, 1180)}
    uses = {
        "Manager": cases[:6],
        "Owner (Admin)": [cases[0], cases[8], cases[9], cases[10], cases[11], cases[1], cases[3], cases[6]],
        "Warehouse worker": [cases[0], cases[6], cases[7]],
        "Client": [cases[0], cases[12], cases[13], cases[5]],
    }
    body = [f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#fafafa" stroke="#333" stroke-width="3" rx="12"/>',
            text(cx, by + 55, "Connecta CRM (system)", 34, weight="bold"),
            text(W / 2, 70, "Connecta CRM – use-case diagram (4 actors, 14 use cases)", 40, weight="bold")]
    rx = 300
    for a, (ax, ay) in actors.items():
        for c in uses[a]:
            ex = cx - rx if ax < cx else cx + rx
            body.append(f'<line x1="{ax + (60 if ax < cx else -60)}" y1="{ay + 60}" x2="{ex}" y2="{cy[c]}" '
                        f'stroke="#888" stroke-width="2.5"/>')
    for c, y in cy.items():
        body.append(f'<ellipse cx="{cx}" cy="{y}" rx="{rx}" ry="42" fill="#e8f0fe" stroke="#333" stroke-width="3"/>')
        body.append(text(cx, y + 10, c, 27))
    for a, (ax, ay) in actors.items():
        body.append(actor(ax, ay, a))
    return svg(W, H, "".join(body), "use_case_diagram")


# ------------------------------------------------------------------ architecture
def box(x, y, w, h, title, lines, fill="#fff"):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#333" stroke-width="3" rx="14"/>',
           text(x + w / 2, y + 48, title, 32, weight="bold")]
    for i, s in enumerate(lines):
        out.append(text(x + w / 2, y + 100 + i * 40, s, 26))
    return "".join(out)


def arrow(x1, y1, x2, y2, label="", both=False, lx=None, ly=None):
    start = ' marker-start="url(#arrow)"' if both else ""
    out = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#333" stroke-width="3" marker-end="url(#arrow)"{start}/>'
    if label:
        out += text(lx if lx is not None else (x1 + x2) / 2 + 14, ly if ly is not None else (y1 + y2) / 2 + 8,
                    label, 24, "start", fill="#444")
    return out


def architecture():
    W, H = 2400, 1520
    body = [text(W / 2, 70, "Connecta CRM – architecture", 40, weight="bold")]
    body.append(box(100, 160, 600, 330, "Frontend (browser)",
                    ["HTML pages from Jinja2 templates", "CSS: light / dark theme, phone layout",
                     "JavaScript: totals, menu, barcode camera", "Users: owner, managers,", "warehouse, clients"], "#e8f0fe"))
    body.append(f'<rect x="900" y="130" width="1000" height="1000" fill="#fff8e6" stroke="#333" stroke-width="3" '
                f'stroke-dasharray="14,10" rx="18"/>')
    body.append(text(1400, 175, "Server: PythonAnywhere (free plan, HTTPS)", 30, weight="bold"))
    body.append(box(960, 210, 880, 420, "Backend: Python + Flask",
                    ["src/app.py – home, orders, order page, database", "src/features/*.py – one file per part (Blueprint):",
                     "access, login, business, flow (clients), tasks,", "warehouse, products, reports, invoice, reorder,",
                     "accounts, password_reset, mail, backup,", "security, i18n (EN / RU / KZ); roles checked",
                     "wsgi.py – entry point for the server"]))
    body.append(box(960, 840, 400, 250, "db.py", ["connection, SQL with ?", "parameters, transactions",
                                                   "chooses SQLite or", "PostgreSQL (.env)"]))
    body.append(box(1440, 840, 400, 250, "SQLite", ["connecta.db (one file,", "made from seed/), 16 tables,",
                                                    "22 triggers, 3 views, 18 indexes"], "#e9f7ef"))
    body.append(box(2000, 840, 330, 250, "PostgreSQL", ["optional (cloud", "or local server)", "via db_pg.py"], "#e9f7ef"))
    body.append(box(2000, 300, 330, 260, "Gmail SMTP", ["real e-mails:", "confirm, reset,", "order news", "(features/mail.py)"],
                    "#fdecea"))
    body.append(box(100, 840, 600, 250, "GitHub", ["code of all 6 students", "each from his own account",
                                                   "uploaded to the server"], "#f3e8fd"))
    body.append(box(960, 1260, 880, 200, "Tests: pytest", ["286 automatic tests (fake mail server,", "a fresh test database for every test)"],
                    "#eef2f7"))
    body.append(arrow(700, 300, 960, 300, "HTTPS request", both=False, lx=720, ly=285))
    body.append(arrow(960, 420, 700, 420, "HTML page", lx=740, ly=455))
    body.append(arrow(1160, 630, 1160, 840))
    body.append(arrow(1360, 965, 1440, 965, both=True))
    body.append(f'<path d="M1160,1090 L1160,1170 L2165,1170 L2165,1090" fill="none" stroke="#333" stroke-width="3" '
                f'marker-end="url(#arrow)"/>')
    body.append(text(2165, 1210, "or PostgreSQL (DATABASE_URL in .env)", 24, fill="#444"))
    body.append(arrow(1840, 430, 2000, 430, "SMTP", lx=1870, ly=415))
    body.append(arrow(700, 965, 960, 560, "code (deploy)", lx=560, ly=720))
    return svg(W, H, "".join(body), "architecture")


for name, make in (("er_diagram", er_diagram), ("use_case_diagram", use_case_diagram), ("architecture", architecture)):
    with open(f"{OUT}/{name}.svg", "w") as f:
        f.write(make())
    w, h, S = SIZES[name]
    print(name, w, h, S)

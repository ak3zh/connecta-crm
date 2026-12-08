"""Make seed/more_demo_data.sql – the bigger demo data (all names, phones and companies are fictional).

    python3 seed/make_more_demo_data.py

The same file every time (random.seed). What is inside:
  - Connecta Wholesale (business 1): 2 more managers, 35 more clients (shops, cafes, car services ...),
    40 more products, 110 more orders from September to December 2026, tasks
  - a NEW business 3, Dala Electronics (a shop of electronics in Almaty): 2 managers, a storekeeper,
    15 clients, 20 products, 40 orders, tasks
  - Aida Print House (business 2) stays EMPTY on purpose (the demo of a new business).
  - seed/demo_debts.sql: 8 more orders DELIVERED ON CREDIT ("в долг", orders 7001-7008), some paid in part –
    the Client debts page (PAYMENTS). Its own random numbers: more_demo_data.sql stays the same.
  - seed/demo_purchases.sql: suppliers of businesses 1 and 3, the cost price and supplier of products 101-160,
    VAT payers (Database 3.0: profit, "What to buy", VAT). No random numbers: a formula of the product id.
    Only this file: python3 seed/make_more_demo_data.py --purchases
The ids start far from the small sample data (clients 201, products 101, orders 6001 ...), so the file can be
added to a database that is already in use (seed/add_more_demo_data.py) without touching its rows.
Plain INSERTs only: the same file works on SQLite and on PostgreSQL."""
import datetime as dt
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import kz  # noqa: E402  (bin_is_valid: the BIN check digit)

random.seed(2026)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "more_demo_data.sql")
PURCHASES_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_purchases.sql")
DEBTS_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_debts.sql")
DEMO_HASH = ("scrypt:32768:8:1$SD7rn0n3Vx9kB2rj$fd41e74ab185433f6e32369ac9aad9a7516cc1431a8a7e895be051ec6b4fb73a6117"
             "42e4052a025d8b6ede399009074b22f8ac30791de3a46da6962005f7bffb")    # = demo1234 (as in connecta_crm.sql)

# ---------- people ----------
NEW_USERS = [  # id, name, e-mail, main role, business, role there
    (11, "Aliya Manager",     "aliya@example.kz",  "Manager",   1, "Manager"),
    (12, "Marat Manager",     "marat@example.kz",  "Manager",   1, "Manager"),
    (13, "Saule Manager",     "saule@example.kz",  "Manager",   3, "Manager"),
    (14, "Daniyar Manager",   "daniyar@example.kz", "Manager",  3, "Manager"),
    (15, "Bolat Storekeeper", "bolat@example.kz",  "Warehouse", 3, "Warehouse"),
]
MANAGERS = {1: [2, 3, 11, 12], 3: [13, 14]}

# ---------- clients ----------
WHOLESALE_CLIENTS = [  # name, company (None = a private person)
    ("Asel Mini-Market", "Asel Trade LLP"), ("Baiterek Grocery", "Baiterek Food LLP"), ("Kokzhiek Flowers", None),
    ("Tulpar Car Service", "Tulpar Auto LLP"), ("Shanyrak Cafe", "Shanyrak Food Service"),
    ("Medeu Coffee Point", None), ("Altyn Dala Shop", "Altyn Dala LLP"), ("Esil Auto Parts", "Esil Motors LLP"),
    ("Samal Bakery", "Samal Bake LLP"), ("Arman Hotel", "Arman Hospitality LLP"), ("Zhuldyz Market", None),
    ("Nomad Coffee Bar", "Nomad Drinks LLP"), ("Kaspi Street Kiosk", None), ("Ayala Gift Shop", None),
    ("Orda Restaurant", "Orda Group LLP"), ("Saryarka Taxi Park", "Saryarka Transport LLP"),
    ("Bereke Supermarket", "Bereke Retail LLP"), ("Dostar Flowers", None), ("Kunai Office Center", "Kunai Estate LLP"),
    ("Talgar Car Wash", None), ("Mereke Event Agency", "Mereke Events LLP"), ("Aksu Canteen", "Aksu Food LLP"),
    ("Kazyna Minimart", None), ("Ulytau Tyres", "Ulytau Tyre LLP"), ("Shymbulak Ski Cafe", "Shymbulak Rest LLP"),
    ("Aigerim Beauty Salon", None), ("Nur Pharmacy", "Nur Pharm LLP"), ("Atameken School Canteen", "Atameken Edu"),
    ("Kerey Logistics", "Kerey Cargo LLP"), ("Zhetysu Wedding Hall", "Zhetysu Events LLP"),
    ("Almaly Grocery", None), ("Sputnik Garage", None), ("Koktem Florist", None),
    ("Arai Coffee House", "Arai Food LLP"), ("Ozen Fitness Club", "Ozen Sport LLP"),
]
ELECTRONICS_CLIENTS = [
    ("Bilim School No. 7", "City Education Department"), ("Kurylys Office", "Kurylys Build LLP"),
    ("Sapa Dental Clinic", "Sapa Med LLP"), ("Tengri Coworking", "Tengri Space LLP"), ("Erzhan Akhmetov", None),
    ("Madina Seitkali", None), ("Qala Hotel", "Qala Hospitality LLP"), ("Steppe IT Studio", "Steppe Soft LLP"),
    ("Arna Notary Office", None), ("Kaz Logistic Hub", "KLH LLP"), ("Daryn Gaming Club", "Daryn Play LLP"),
    ("Aruzhan Tazhibayeva", None), ("Baspana Realty", "Baspana Group LLP"), ("Orken Kindergarten", "Orken Kids LLP"),
    ("Zangar Law Firm", "Zangar Legal LLP"),
]

# ---------- products ----------
WHOLESALE_PRODUCTS = [  # name, price in tenge
    ("Roses (pack of 50)", 23000), ("Tulips (pack of 25)", 9500), ("Chrysanthemums (pack of 20)", 8000),
    ("Lilies (pack of 10)", 11000), ("Flower wrap paper (roll)", 2500), ("Gift ribbon (10 m)", 900),
    ("Gift box large", 4500), ("Greeting card", 450), ("Car oil 1L", 4200), ("Car oil 4L", 15500),
    ("Brake fluid 0.5L", 2300), ("Antifreeze 5L", 8900), ("Windshield washer 4L", 1900), ("Air filter", 3800),
    ("Oil filter", 2700), ("Spark plugs (set of 4)", 9600), ("Car battery 60Ah", 42000), ("Wiper blades (pair)", 5200),
    ("Coffee beans 500g", 5200), ("Coffee beans 3kg", 27000), ("Ground coffee 250g", 2900), ("Green tea 100 bags", 3400),
    ("Black tea 1kg", 6800), ("Sugar 10kg", 6500), ("Paper cups 250ml (100 pcs)", 2400),
    ("Cup lids (100 pcs)", 1500), ("Milk 3.2% 1L (12 pcs)", 7800), ("Chocolate syrup 1L", 4100),
    ("Croissants frozen (50 pcs)", 16500), ("Mineral water 0.5L (12 pcs)", 2600), ("Juice 1L (12 pcs)", 8400),
    ("Napkins (pack of 500)", 1800), ("Dish soap 5L", 3900), ("Floor cleaner 5L", 4600), ("Trash bags 120L (50 pcs)", 3300),
    ("Hand soap 5L", 4300), ("Paper towels (6 rolls)", 2100), ("Rubber gloves (100 pcs)", 2800),
    ("Disposable forks (100 pcs)", 1200), ("Food containers 1L (50 pcs)", 5600),
]
ELECTRONICS_PRODUCTS = [
    ("Laptop 15.6 inch, 16 GB", 389000), ("Laptop 14 inch, 8 GB", 249000), ("Monitor 24 inch", 79000),
    ("Monitor 27 inch", 119000), ("Keyboard and mouse set", 14500), ("Wireless mouse", 6900),
    ("USB flash drive 64 GB", 4900), ("External SSD 1 TB", 45000), ("Wi-Fi router", 23500),
    ("Network switch 8 ports", 17800), ("Laser printer", 98000), ("Printer toner", 21000),
    ("Webcam Full HD", 18900), ("Headset with microphone", 12500), ("Projector", 215000),
    ("UPS 1000 VA", 54000), ("HDMI cable 2 m", 2900), ("Smartphone 128 GB", 159000),
    ("Tablet 10 inch", 129000), ("Power bank 20000 mAh", 13900),
]

TASKS = [
    "Call {c} about the next order", "Send the new price list to {c}", "Confirm delivery time with {c}",
    "Ask {c} to pay the invoice", "Offer {c} the discount for a big order", "Visit {c} and show new products",
    "Check stock for the order of {c}", "Send the contract to {c}",
]


def ean13(code12):
    """A real EAN-13: the 13th digit is the check digit."""
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(code12))
    return code12 + str((10 - total % 10) % 10)


def q(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def insert(table, columns, rows):
    lines = ",\n".join(" (" + ", ".join(q(v) for v in row) + ")" for row in rows)
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES\n{lines};\n"


BIN_RANDOM = random.Random(77)                       # its own random numbers: the rest of the file stays the same


def make_bin(created):
    """A fictional BIN of a company: YYMM of registration + 4 (a legal entity) + 0 + 5 digits + the check digit."""
    while True:
        year = BIN_RANDOM.randint(2010, 2025) % 100
        start = f"{year:02d}{BIN_RANDOM.randint(1, 12):02d}40{BIN_RANDOM.randint(0, 99999):05d}"
        for last in "0123456789":
            if kz.bin_is_valid(start + last):
                return start + last


DEBT_RANDOM = random.Random(99)                      # its own random numbers, like BIN_RANDOM
# (business, share already paid) of each order on credit: 0 = nothing paid yet
DEBT_PLAN = [(1, 0), (1, 0.3), (1, 0.5), (1, 0), (1, 0.6), (1, 0.25), (3, 0), (3, 0.4)]


def make_debts(clients, products):
    """Orders delivered on credit: New -> Delivered (no Paid step), a part of them paid in cash / Kaspi / transfer."""
    orders, items, history, payments = [], [], [], []
    oid, iid, hid, pay_id = 7001, 3001, 3001, 9001
    today = dt.date(2026, 12, 8)
    used = set()
    for business, share in DEBT_PLAN:
        companies = [c for c in clients if c[7] == business and c[3] and c[0] not in used]
        client = DEBT_RANDOM.choice(companies)
        used.add(client[0])
        manager = client[4]
        when = dt.date(2026, 10, 15) + dt.timedelta(days=DEBT_RANDOM.randint(0, 45))
        delivery = when + dt.timedelta(days=DEBT_RANDOM.randint(1, 4))
        goods = [p for p in products if p[5] == business]
        total = 0
        for product in DEBT_RANDOM.sample(goods, DEBT_RANDOM.randint(2, 4) if business == 1 else 2):
            qty = DEBT_RANDOM.randint(5, 20) if business == 1 else DEBT_RANDOM.randint(1, 3)
            items.append((iid, oid, product[0], qty, product[2]))
            total += qty * product[2]
            iid += 1
        orders.append((oid, client[0], manager, when.isoformat(), delivery.isoformat(), "Delivered", total))
        history.append((hid, oid, None, "New", f"{when.isoformat()} 10:{DEBT_RANDOM.choice(['00', '15', '30'])}", manager))
        history.append((hid + 1, oid, "New", "Delivered", f"{delivery.isoformat()} 15:00", manager))
        hid += 2
        if share:
            paid = max(1000, round(total * share / 1000) * 1000)
            day = delivery + dt.timedelta(days=DEBT_RANDOM.randint(1, max(1, (today - delivery).days - 1)))
            payments.append((pay_id, oid, paid, min(day, today).isoformat(),
                             DEBT_RANDOM.choice(["Cash", "Kaspi", "Bank transfer"]), manager))
            pay_id += 1
        oid += 1
    out = ["-- Demo orders delivered ON CREDIT (\"в долг\") for the Client debts page. Made by seed/make_more_demo_data.py.",
           "-- Loaded after more_demo_data.sql by db.reset_db(); added to a working database by",
           "-- python seed/add_more_demo_data.py --debts. All names are fictional.", ""]
    out.append(insert("orders", ["order_id", "client_id", "user_id", "order_date", "delivery_date", "status",
                                 "total_amount"], orders))
    out.append(insert("order_items", ["order_item_id", "order_id", "product_id", "quantity", "unit_price"], items))
    out.append(insert("order_status_history", ["history_id", "order_id", "old_status", "new_status", "changed_at",
                                               "changed_by"], history))
    out.append(insert("payments", ["payment_id", "order_id", "amount", "paid_at", "method", "user_id"], payments))
    with open(DEBTS_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"{DEBTS_OUT}: {len(orders)} orders on credit, {len(payments)} part payments")


# Suppliers of the bigger demo data: id, business, name, phone, days to deliver, the products (first id, last id) it brings
SUPPLIERS = [
    (5, 1, "Clean Pro Astana", "+77017001004", 7, [(132, 140)]),
    (6, 3, "TechImport KZ", "+77017003001", 10, [(141, 150), (158, 160)]),
    (7, 3, "Office Print Supply", "+77017003002", 6, [(151, 157)]),
]
# Products 101-131 of business 1 come from the suppliers of the small sample data (connecta_crm.sql: 1-3; 4 = print house)
SAMPLE_SUPPLIERS = [(1, [(101, 108)]), (2, [(109, 118)]), (3, [(119, 131)])]
NO_COST = {106, 139, 157}                             # the cost price is not known yet: the profit page says so


def make_purchases():
    """Suppliers, cost prices (65-80 % of the price, rounded to 10 tenge) and VAT payers for the bigger demo data."""
    prices = {}
    for first, items in ((101, WHOLESALE_PRODUCTS), (101 + len(WHOLESALE_PRODUCTS), ELECTRONICS_PRODUCTS)):
        for k, (_, price) in enumerate(items):
            prices[first + k] = price
    supplier_of = {}
    for supplier_id, ranges in SAMPLE_SUPPLIERS + [(s[0], s[5]) for s in SUPPLIERS]:
        for first, last in ranges:
            for pid in range(first, last + 1):
                supplier_of[pid] = supplier_id
    out = ["-- Suppliers, cost prices and VAT payers of the bigger demo data (Database 3.0). Made by",
           "-- seed/make_more_demo_data.py --purchases. Loaded after demo_debts.sql by db.reset_db(); added to a working",
           "-- database by python seed/add_more_demo_data.py --purchases. All names and phones are fictional.", ""]
    out.append(insert("suppliers", ["supplier_id", "business_id", "name", "phone", "lead_days"],
                      [s[:5] for s in SUPPLIERS]))
    for pid, price in sorted(prices.items()):
        cost = None if pid in NO_COST else round(price * (0.65 + (pid * 7 % 6) * 0.03) / 10) * 10
        out.append(f"UPDATE products SET cost_price = {q(cost)}, supplier_id = {supplier_of[pid]} WHERE product_id = {pid};")
    out.append("UPDATE businesses SET vat_payer = 1 WHERE business_id = 3;")
    with open(PURCHASES_OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"{PURCHASES_OUT}: {len(SUPPLIERS)} suppliers, {len(prices)} products")


def slug(name):
    return "".join(ch for ch in name.lower().replace(" ", ".") if ch.isalnum() or ch == ".").strip(".")


def main():
    out = ["-- Bigger demo data for Connecta CRM (all fictional). Made by seed/make_more_demo_data.py – do not edit by hand.",
           "-- Loaded after connecta_crm.sql by db.reset_db(); added to a working database by seed/add_more_demo_data.py.",
           "-- Business 2 (Aida Print House) stays empty on purpose.", ""]
    out.append(insert("businesses", ["business_id", "name", "created_at"], [(3, "Dala Electronics", "2026-09-10 09:00")]))
    out.append(insert("users", ["user_id", "full_name", "email", "role", "password_hash", "email_confirmed_at"],
                      [(u[0], u[1], u[2], u[3], DEMO_HASH, "2026-09-01 09:00") for u in NEW_USERS]))
    members = [(u[4], u[0], u[5]) for u in NEW_USERS] + [(3, 1, "Admin")]
    out.append(insert("business_members", ["business_id", "user_id", "role"], members))

    clients, cid = [], 201
    for business, names in ((1, WHOLESALE_CLIENTS), (3, ELECTRONICS_CLIENTS)):
        for name, company in names:
            created = dt.date(2026, 9, 1) + dt.timedelta(days=random.randint(0, 45))
            email = f"{slug(name)}@example.kz" if random.random() < 0.45 else None
            clients.append((cid, name, f"+77020{cid:06d}"[:12], company, random.choice(MANAGERS[business]),
                            created.isoformat(), email, business, make_bin(created) if company else None))
            cid += 1
    out.append(insert("clients", ["client_id", "full_name", "phone", "company_name", "assigned_user_id", "created_at",
                                  "email", "business_id", "bin"], clients))

    products, pid = [], 101
    for business, items, prefix in ((1, WHOLESALE_PRODUCTS, "48701231"), (3, ELECTRONICS_PRODUCTS, "48709872")):
        for name, price in items:
            stock = 0 if random.random() < 0.08 else random.randint(3, 180 if business == 1 else 40)
            products.append((pid, name, price, stock, ean13(prefix + f"{pid:04d}"), business))
            pid += 1
    out.append(insert("products", ["product_id", "product_name", "price", "stock_quantity", "barcode", "business_id"],
                      products))

    by_business = {b: [c for c in clients if c[7] == b] for b in (1, 3)}
    goods = {b: [p for p in products if p[5] == b] for b in (1, 3)}
    orders, items, history = [], [], []
    oid, iid, hid = 6001, 1001, 1001
    start, today = dt.date(2026, 9, 3), dt.date(2026, 12, 8)
    for business, count in ((1, 110), (3, 40)):
        days = sorted(random.randint(0, (today - start).days) for _ in range(count))
        for day in days:
            when = start + dt.timedelta(days=day)
            known = [c for c in by_business[business] if dt.date.fromisoformat(c[5]) <= when]   # clients by then
            client = random.choice(known or by_business[business][:1])
            if when < dt.date.fromisoformat(client[5]):
                when = dt.date.fromisoformat(client[5])
            manager = client[4] if random.random() < 0.8 else random.choice(MANAGERS[business])
            delivery = when + dt.timedelta(days=random.randint(1, 5))
            age = (today - when).days
            if random.random() < 0.06:
                status = "Cancelled"
            elif age > 20:
                status = "Delivered"
            elif age > 7:
                status = random.choice(["Paid", "Delivered", "Delivered"])
            else:
                status = random.choice(["New", "New", "Paid"])
            lines = random.sample(goods[business], random.randint(1, 4 if business == 1 else 3))
            total = 0
            for product in lines:
                qty = random.randint(1, 12) if business == 1 else random.randint(1, 4)
                items.append((iid, oid, product[0], qty, product[2]))
                total += qty * product[2]
                iid += 1
            orders.append((oid, client[0], manager, when.isoformat(), delivery.isoformat(), status, total))
            t0 = dt.datetime.combine(when, dt.time(9 + random.randint(0, 8), random.choice([0, 15, 30, 45])))
            steps = {"New": [], "Paid": ["Paid"], "Delivered": ["Paid", "Delivered"], "Cancelled": ["Cancelled"]}[status]
            history.append((hid, oid, None, "New", t0.strftime("%Y-%m-%d %H:%M"), manager))
            hid += 1
            old = "New"
            for k, new in enumerate(steps, start=1):
                at = t0 + dt.timedelta(days=k if new != "Delivered" else (delivery - when).days or 1, hours=k)
                history.append((hid, oid, old, new, at.strftime("%Y-%m-%d %H:%M"), manager))
                hid += 1
                old = new
            oid += 1
    out.append(insert("orders", ["order_id", "client_id", "user_id", "order_date", "delivery_date", "status",
                                 "total_amount"], orders))
    out.append(insert("order_items", ["order_item_id", "order_id", "product_id", "quantity", "unit_price"], items))
    out.append(insert("order_status_history", ["history_id", "order_id", "old_status", "new_status", "changed_at",
                                               "changed_by"], history))

    tasks, tid = [], 101
    for business, count in ((1, 24), (3, 8)):
        for _ in range(count):
            client = random.choice(by_business[business])
            due = dt.datetime(2026, 11, 10, 10) + dt.timedelta(days=random.randint(0, 40), hours=random.randint(0, 7))
            if due.date() < dt.date(2026, 12, 1):
                status = "Done" if random.random() < 0.75 else "Overdue"
            elif due.date() < today:
                status = random.choice(["Done", "Overdue"])
            else:
                status = "Open"
            title = random.choice(TASKS).format(c=client[1])
            tasks.append((tid, client[0], client[4], title, due.strftime("%Y-%m-%d %H:%M"), status))
            tid += 1
    out.append(insert("tasks", ["task_id", "client_id", "user_id", "title", "due_time", "status"], tasks))
    # Order of tasks: an open task waits for another open task of the same client (none waits for a done one)
    deps = []
    for a in tasks:
        for b in tasks:
            if a[0] < b[0] and a[1] == b[1] and a[5] == b[5] == "Open" and len(deps) < 3:
                deps.append((b[0], a[0]))
    if deps:
        out.append(insert("task_dependencies", ["task_id", "depends_on_task_id"], deps))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"{OUT}: {len(clients)} clients, {len(products)} products, {len(orders)} orders, "
          f"{len(items)} order lines, {len(tasks)} tasks, {len(deps)} task links")
    make_debts(clients, products)
    make_purchases()


if __name__ == "__main__":
    if "--purchases" in sys.argv:
        make_purchases()
    else:
        main()

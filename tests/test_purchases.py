"""Database 3.0: ABC analysis, profit, files for the accountant, VAT 16 %, suppliers and "What to buy",
the migration of a working database. Runs on SQLite and on PostgreSQL."""
import sqlite3
from datetime import date
from urllib.parse import unquote

import pytest

import db
from conftest import count
from features import analytics, purchases
from test_access import log_in
from test_more_demo_data import big, loader  # noqa: F401  (big: the database with the bigger demo data)


def run(sql, *params):
    conn = db.connect()
    conn.execute(sql, params)
    conn.close()


def owner(client, business=1):
    log_in(client, "user", 1, "Aida Owner", "Admin")
    with client.session_transaction() as session:
        session["login"] = {**session["login"], "business_id": business}


# ---------- ABC analysis ----------

def test_abc_classes_follow_the_running_share():
    rows = [{"name": n, "revenue": v} for n, v in (("a", 50), ("b", 30), ("c", 10), ("d", 6), ("e", 4))]
    result = analytics.abc_classes(rows)
    # running share BEFORE each row: 0, 50, 80, 90, 96 -> A, A, B, B, C
    assert [r["abc"] for r in result] == ["A", "A", "B", "B", "C"]
    assert [round(r["running"]) for r in result] == [50, 80, 90, 96, 100]
    summary = analytics.summary(result)
    assert summary["A"]["count"] == 2 and round(summary["A"]["share"]) == 80 and summary["C"]["revenue"] == 4
    assert analytics.abc_classes([]) == []


def test_abc_page_of_the_owner(client):
    owner(client)
    page = client.get("/reports/abc?from=2026-10&to=2026-10").get_data(as_text=True)
    # Car oil 5L: 126 000 of 210 500 = 60 % -> A; Roses 62 500 -> running 60 % before it -> A
    assert "Car oil 5L" in page and "abc-tag abc-A" in page and "Not sold at all in this period" in page
    assert client.get("/reports/abc?from=bad").status_code == 200        # a wrong month is ignored


# ---------- profit ----------

def profit():
    conn = db.connect()
    try:
        return analytics.profit_of(conn, 1, "2026-10", "2026-10")
    finally:
        conn.close()


def test_profit_is_revenue_minus_cost(client):
    products, clients, totals, no_cost = profit()
    # Roses 5 × (12 500 − 9 000) + Gift box 1 × 1 100 + Car oil 7 × 4 500 + Coffee 2 × 2 900
    assert totals == {"revenue": 210500, "cost": 154600, "profit": 55900, "margin": pytest.approx(26.56, abs=0.01)}
    assert [p["name"] for p in products][:2] == ["Car oil 5L", "Roses (pack of 25)"]
    assert no_cost == {"revenue": 0, "products": []}
    assert sum(c["profit"] for c in clients) == 55900


def test_profit_leaves_out_products_without_a_cost_price(client):
    run("UPDATE products SET cost_price = NULL WHERE product_id = 4")
    _, _, totals, no_cost = profit()
    assert totals["revenue"] == 191500 and totals["profit"] == 50100
    assert no_cost == {"revenue": 19000, "products": ["Coffee beans 1kg"]}
    owner(client)
    page = client.get("/reports/profit?from=2026-10&to=2026-10").get_data(as_text=True)
    assert "Not counted" in page and "Coffee beans 1kg" in page


def test_reports_are_only_for_the_owner(client):
    client.application.config["DEMO_MODE"] = False
    log_in(client, "user", 2, "Dana Manager", "Manager")
    for path in ["/reports/abc", "/reports/profit", "/accounting", "/accounting/debts.csv"]:
        assert client.get(path).status_code == 403, path
    assert client.post("/accounting/vat", data={"vat_payer": "0"}).status_code == 403
    owner(client)
    for path in ["/reports/abc", "/reports/profit", "/accounting", "/reports"]:
        page = client.get(path)
        assert page.status_code == 200, path
        assert "ABC analysis" in page.get_data(as_text=True)              # the tabs of the reports


# ---------- for the accountant: CSV and VAT ----------

def test_vat_inside_a_total():
    assert db.VAT_RATE == 16
    assert db.vat_in(116000) == 16000 and db.vat_in(28000) == 3862.07 and db.vat_in(0) == 0


def test_orders_csv_opens_in_excel(client):
    owner(client)
    response = client.get("/accounting/orders.csv?month=2026-10")
    assert response.mimetype == "text/csv" and "connecta_orders_2026-10.csv" in response.headers["Content-Disposition"]
    text = response.data.decode("utf-8")
    assert text.startswith("﻿")                                        # BOM: Excel reads Cyrillic letters
    lines = text.lstrip("﻿").splitlines()
    assert lines[0] == "Order;Date;Client;Company;BIN / IIN;Manager;Status;Total;including VAT;Paid so far;Still owed"
    assert lines[1] == "5001;2026-10-12;Aru Flowers;Aru Flowers LLP;180340012346;Dana Manager;Delivered;" \
                       "28000,00;3862,07;28000,00;0,00"
    assert len(lines) == 5
    assert client.get("/accounting/orders.csv?month=10-2026").status_code == 404
    assert client.get("/accounting/clients.csv?month=2026-10").status_code == 404


def test_csv_in_russian_and_without_vat(client):
    owner(client)
    client.post("/accounting/vat", data={"vat_payer": "0"})
    assert count("SELECT vat_payer FROM businesses WHERE business_id = 1") == 0
    client.get("/?lang=ru")
    head = client.get("/accounting/orders.csv?month=2026-10").data.decode("utf-8-sig").splitlines()[0]
    assert head.startswith("Заказ;") and "НДС" not in head
    payments = client.get("/accounting/payments.csv?month=2026-10").data.decode("utf-8-sig").splitlines()
    assert len(payments) == 3 and "Оплата;" in payments[0]                  # 5001 and 5002 were paid in October


def test_vat_on_the_order_page_and_invoice(client):
    owner(client)
    assert "including VAT 16%" in client.get("/orders/5001").get_data(as_text=True)
    text = client.get("/orders/5001/invoice.txt").data.decode("utf-8-sig")
    assert "в т.ч. НДС" in text and "3 862,07 ₸" in text
    docx = client.get("/orders/5001/invoice.docx").data
    import io
    import zipfile
    xml = zipfile.ZipFile(io.BytesIO(docx)).read("word/document.xml").decode("utf-8")
    assert "в т.ч. НДС" in xml and "3 862,07 ₸" in xml
    client.post("/accounting/vat", data={"vat_payer": "0"})
    assert "including VAT" not in client.get("/orders/5001").get_data(as_text=True)
    assert "НДС" not in client.get("/orders/5001/invoice.txt").data.decode("utf-8-sig")


def test_accounting_page_counts_the_rows(client):
    owner(client)
    page = client.get("/accounting?month=2026-10").get_data(as_text=True)
    assert "For the accountant" in page and "VAT" in page and "16 000 ₸" in page   # the example: 116 000 includes 16 000


# ---------- what to buy ----------

def test_plan_of_one_product():
    product = {"sold": 12, "stock_quantity": 8, "lead_days": 5}
    assert purchases.plan(product)["buy"] == 0                              # 8 / 0.4 = 20 days > 5 + 3
    product = {"sold": 60, "stock_quantity": 5, "lead_days": 5}
    result = purchases.plan(product)                                        # 2 a day: 2.5 days left
    assert result["per_day"] == 2 and result["days_left"] == 2.5 and result["buy"] == 2 * (5 + 14) - 5
    assert purchases.plan({"sold": 0, "stock_quantity": 0, "lead_days": None})["buy"] == 0   # nobody buys it
    assert purchases.plan({"sold": 3, "stock_quantity": 0, "lead_days": None})["lead"] == 7  # no supplier: 7 days


def test_what_to_buy_groups_by_supplier(client):
    run("UPDATE products SET stock_quantity = 1 WHERE product_id = 3")      # Car oil: 7 sold in October, 1 left
    conn = db.connect()
    try:
        groups = purchases.to_buy(conn, 1, today=date(2026, 10, 25))
    finally:
        conn.close()
    assert [g["supplier"] for g in groups] == ["KazOil Distribution"]
    item = groups[0]["items"][0]
    assert item["product_name"] == "Car oil 5L" and item["buy"] == 4        # ceil(7 / 30 × (5 + 14)) − 1
    assert groups[0]["sum"] == 4 * 13500
    link = unquote(groups[0]["messages"]["ru"])
    assert link.startswith("https://wa.me/77017001002?text=") and "Car oil 5L — 4 шт." in link
    assert "Car oil 5L — 4 дана" in unquote(groups[0]["messages"]["kk"])


def test_purchases_page_and_forms(client):
    owner(client)
    page = client.get("/purchases").get_data(as_text=True)
    assert "What to buy" in page and "KazOil Distribution" in page and "Paper World Almaty" not in page
    client.post("/purchases/suppliers", data={"name": "Steppe Logistics", "phone": "+7 701 700 10 09", "lead_days": "6"})
    assert count("SELECT lead_days FROM suppliers WHERE name = 'Steppe Logistics' AND business_id = 1") == 6
    client.post("/purchases/suppliers", data={"name": "Bad phone", "phone": "12345", "lead_days": "6"})
    client.post("/purchases/suppliers", data={"name": "Too slow", "phone": "", "lead_days": "90"})
    assert count("SELECT COUNT(*) FROM suppliers WHERE name IN ('Bad phone', 'Too slow')") == 0
    client.post("/purchases/products/2", data={"cost_price": "2 100", "supplier_id": "2"})
    assert count("SELECT cost_price FROM products WHERE product_id = 2") == 2100
    client.post("/purchases/products/2", data={"cost_price": "0", "supplier_id": "2"})
    client.post("/purchases/products/2", data={"cost_price": "2000", "supplier_id": "4"})    # the print house's supplier
    assert count("SELECT cost_price FROM products WHERE product_id = 2") == 2100
    page = client.get("/purchases").get_data(as_text=True)
    assert "cost price must be more than 0" in page or "another business" in page


def test_storekeeper_opens_what_to_buy_a_client_does_not(client):
    client.application.config["DEMO_MODE"] = False
    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    assert client.get("/purchases").status_code == 200
    assert client.get("/reports/profit").status_code == 403
    log_in(client, "client", 101, "Aru Flowers", None)
    assert client.get("/purchases").status_code in (302, 403)


def test_database_rules_of_suppliers(client):
    conn = db.connect()
    try:
        for sql, message in (("UPDATE products SET supplier_id = 4 WHERE product_id = 1", "another business"),
                             ("UPDATE products SET cost_price = 0 WHERE product_id = 1", "cost_price"),
                             ("INSERT INTO suppliers (supplier_id, business_id, name, lead_days) "
                              "VALUES (90, 1, 'Slow', 61)", "lead_days"),
                             ("INSERT INTO suppliers (supplier_id, business_id, name, phone) "
                              "VALUES (91, 1, 'Phone', '8701')", "phone"),
                             ("UPDATE businesses SET vat_payer = 2 WHERE business_id = 1", "vat_payer")):
            with pytest.raises(sqlite3.IntegrityError, match=message):
                conn.execute(sql)
        conn.execute("INSERT INTO products (product_id, product_name, price, stock_quantity, barcode, business_id, "
                     "cost_price, supplier_id) VALUES (50, 'A4 paper (box)', 9000, 10, '2000000000503', 2, 6500, 4)")
    finally:
        conn.close()
    assert count("SELECT supplier_id FROM products WHERE product_id = 50") == 4


def test_rule_tests_page_has_the_supplier_rule(client):
    page = client.get("/tests").get_data(as_text=True)
    assert "Supplier of another business" in page


# ---------- a working database gets the new part ----------

def old_database():
    """The database as it was before PURCHASES (Database 3.0): no SUPPLIERS, no cost price, no VAT payer."""
    conn = db.connect()
    if db.using_postgres():
        conn.execute_raw("DROP FUNCTION business_product_supplier_check() CASCADE")   # and its trigger
        conn.execute_raw("DROP TABLE suppliers CASCADE")
        conn.execute_raw("ALTER TABLE products DROP COLUMN cost_price, DROP COLUMN supplier_id")
        conn.execute_raw("ALTER TABLE businesses DROP COLUMN vat_payer")
        conn.execute_raw("DELETE FROM schema_catalog WHERE tbl_name = 'suppliers' "
                         "OR name IN ('business_product_supplier_check', 'business_product_supplier', 'idx_products_supplier')")
        conn.close()
        return
    conn.close()
    import os
    with open(db.SQL_FILE, encoding="utf-8") as f:
        script = f.read()
    for name in ("PURCHASES", "PURCHASE DEMO"):
        start = script.index(f"-- {name} begin")
        end = script.index(f"-- {name} end", start)
        script = script[:start] + script[end:]
    os.remove(db.DB_PATH)
    conn = db.connect()
    conn.executescript(script)
    db.fill_payments(conn)
    conn.close()


def test_working_database_gets_suppliers_without_losing_data(client):
    old_database()
    run("UPDATE clients SET full_name = 'Aru Flowers (changed on the site)' WHERE client_id = 101")
    db.ensure_db()                                       # as on the next start of the site
    assert count("SELECT COUNT(*) FROM clients WHERE full_name = 'Aru Flowers (changed on the site)'") == 1
    assert count("SELECT COUNT(*) FROM suppliers") == 0 and count("SELECT COUNT(*) FROM orders") == 4
    assert count("SELECT COUNT(*) FROM products WHERE cost_price IS NULL") == 4
    assert count("SELECT SUM(vat_payer) FROM businesses") == 0
    run("INSERT INTO suppliers (supplier_id, business_id, name) VALUES (1, 2, 'Paper')")
    with pytest.raises(sqlite3.IntegrityError, match="another business"):   # the rule came with the table
        run("UPDATE products SET supplier_id = 1 WHERE product_id = 1")
    db.ensure_db()                                       # the second start changes nothing
    assert count("SELECT COUNT(*) FROM suppliers") == 1


def test_add_purchases_to_a_database_in_use(client):
    old_database()
    module = loader()
    module.add(backup=False)                             # the bigger demo data, as on the working site
    assert module.add_purchases() == 7
    assert count("SELECT cost_price FROM products WHERE product_id = 101") == 18400
    assert count("SELECT COUNT(*) FROM products WHERE cost_price IS NULL") == 3
    assert count("SELECT SUM(vat_payer) FROM businesses") == 2               # Connecta Wholesale and Dala Electronics
    with pytest.raises(SystemExit, match="there already"):
        module.add_purchases()
    assert count("SELECT COUNT(*) FROM suppliers") == 7


def test_bigger_demo_data_has_suppliers_and_cost_prices(big):
    assert count("SELECT COUNT(*) FROM suppliers") == 7
    assert count("SELECT COUNT(*) FROM products WHERE supplier_id IS NULL") == 0
    assert count("SELECT COUNT(*) FROM products p JOIN suppliers s ON s.supplier_id = p.supplier_id "
                 "WHERE s.business_id <> p.business_id") == 0
    assert count("SELECT COUNT(*) FROM products WHERE cost_price >= price") == 0
    owner(big, business=3)
    assert "TechImport KZ" in big.get("/purchases").get_data(as_text=True)


def test_old_backup_without_suppliers_still_restores(client, tmp_path, monkeypatch):
    from features import backup
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    conn = db.connect()
    text, _ = backup.dump(conn)
    conn.close()
    old = "\n".join(line for line in text.splitlines() if not line.startswith("INSERT INTO suppliers "))
    old = old.replace(", cost_price, supplier_id)", ")")                     # rows without the new columns
    old = "\n".join(line.rsplit(", ", 2)[0] + ");" if line.startswith("INSERT INTO products ") else line
                    for line in old.splitlines())
    backup.restore(old)
    assert count("SELECT COUNT(*) FROM products") == 4 and count("SELECT COUNT(*) FROM suppliers") == 0
    assert count("SELECT COUNT(*) FROM products WHERE cost_price IS NULL") == 4

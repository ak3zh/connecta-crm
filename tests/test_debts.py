"""Client debts (PAYMENTS): delivery on credit, payments in parts, the database rules, the Debts page,
the migration of a working database and the demo orders on credit. Runs on SQLite and on PostgreSQL."""
import sqlite3
from datetime import date
from urllib.parse import unquote

import pytest

import db
import kz
from conftest import count
from test_access import log_in
from test_more_demo_data import big, loader  # noqa: F401  (big: the database with the bigger demo data)


def run(sql, *params):
    conn = db.connect()
    conn.execute(sql, params)
    conn.close()


def money(order_id):
    conn = db.connect()
    try:
        return db.money_of(conn, order_id)
    finally:
        conn.close()


def debts():
    conn = db.connect()
    try:
        return db.debts(conn, 1, today=date(2026, 12, 8))
    finally:
        conn.close()


def test_paid_sample_orders_have_their_payment(client):
    # 5001 (Delivered, 28 000) and 5002 (Paid, 126 000) went through the Paid status: paid in full
    assert money(5001) == (28000, 0) and money(5002) == (126000, 0)
    assert count("SELECT COUNT(*) FROM payments WHERE method = 'Paid button'") == 2
    conn = db.connect()
    assert str(conn.execute("SELECT paid_at FROM payments WHERE order_id = 5001").fetchone()[0])[:10] == "2026-10-13"
    conn.close()
    # 5003 and 5004 are New: nothing paid yet, but it is not a debt (not delivered)
    assert money(5003)[0] == 0 and debts() == []
    page = client.get("/debts").get_data(as_text=True)
    assert "Nobody owes us" in page


def test_delivery_on_credit_makes_a_debt(client):
    page = client.post("/orders/5003/status", data={"status": "Delivered"}, follow_redirects=True).get_data(as_text=True)
    assert "Delivered on credit" in page
    total = count("SELECT total_amount FROM orders WHERE order_id = 5003")
    assert money(5003) == (0, total)
    [debt] = debts()
    assert debt["client_id"] == 103 and debt["owed"] == total and debt["order_ids"] == [5003]
    page = client.get("/debts").get_data(as_text=True)
    assert "Sunny Cafe" in page and "№5003" in page and "wa.me/" in page
    assert "Напоминаем об оплате" in unquote(page) and "еске саламыз" in unquote(page)


def test_payments_in_parts_until_paid(client):
    client.post("/orders/5003/status", data={"status": "Delivered"})
    total = count("SELECT total_amount FROM orders WHERE order_id = 5003")      # 19 000
    page = client.post("/orders/5003/payments", data={"amount": "5 000", "method": "Kaspi", "paid_at": "2026-12-01"},
                       follow_redirects=True).get_data(as_text=True)
    assert "payment 5 000 ₸ (Kaspi) saved" in page and money(5003) == (5000, total - 5000)
    assert "Record a payment" in page and "2026-12-01" in page
    # more than still owed: the TRIGGER refuses it, nothing is saved
    page = client.post("/orders/5003/payments", data={"amount": str(total), "method": "Cash"},
                       follow_redirects=True).get_data(as_text=True)
    assert "cannot be more than the order still owes" in page and money(5003) == (5000, total - 5000)
    # the rest: the debt is gone
    page = client.post("/orders/5003/payments", data={"amount": str(total - 5000), "method": "Cash"},
                       follow_redirects=True).get_data(as_text=True)
    assert "paid in full" in page and money(5003) == (total, 0) and debts() == []
    assert "Record a payment" not in page


def test_wrong_payments_are_refused(client):
    client.post("/orders/5003/status", data={"status": "Delivered"})
    for form, text in [({"amount": "abc", "method": "Cash"}, "Write the amount as a number"),
                       ({"amount": "0", "method": "Cash"}, "a payment must be more than 0"),
                       ({"amount": "1000", "method": "Bitcoin"}, "can only be Cash, Kaspi or Bank transfer")]:
        page = client.post("/orders/5003/payments", data=form, follow_redirects=True).get_data(as_text=True)
        assert text in page, form
    assert count("SELECT COUNT(*) FROM payments WHERE order_id = 5003") == 0
    # an order of another business / that does not exist
    assert client.post("/orders/9999/payments", data={"amount": "1", "method": "Cash"}).status_code == 404


def test_database_rules_of_payments(client):
    conn = db.connect()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="more than the order still owes"):
            db.add_payment(conn, 5001, 1, "Cash", "2026-12-01", None)        # 5001 is paid in full
        db.change_order_status(conn, 5004, "New", "Cancelled", None)
        with pytest.raises(sqlite3.IntegrityError, match="the order is cancelled"):
            db.add_payment(conn, 5004, 1000, "Cash", "2026-12-01", None)
        with pytest.raises(sqlite3.IntegrityError):
            db.add_payment(conn, 5003, 1000, "Gold", "2026-12-01", None)    # CHECK (method IN ...)
    finally:
        conn.close()
    assert count("SELECT COUNT(*) FROM payments") == 2                       # only the 2 sample payments


def test_paid_button_pays_the_rest(client):
    total = count("SELECT total_amount FROM orders WHERE order_id = 5004")
    client.post("/orders/5004/payments", data={"amount": "10000", "method": "Cash"})     # a prepayment
    assert money(5004) == (10000, total - 10000)
    client.post("/orders/5004/status", data={"status": "Paid"})
    assert money(5004) == (total, 0)
    assert count("SELECT amount FROM payments WHERE order_id = 5004 AND method = 'Paid button'") == total - 10000
    page = client.get("/orders/5004").get_data(as_text=True)
    assert "Record a payment" not in page                                    # Paid = paid in full


def test_client_card_and_order_page_show_the_debt(client):
    client.post("/orders/5003/status", data={"status": "Delivered"})
    card = client.get("/clients/103").get_data(as_text=True)
    assert "Owes" in card and "19,000 ₸" in card
    page = client.get("/orders/5003").get_data(as_text=True)
    assert "Still owed" in page and "delivered on credit" in page
    page = client.get("/orders/5004?lang=ru").get_data(as_text=True)
    assert "в долг" in page and "Записать оплату" in page


def test_only_staff_see_debts_and_record_payments(client):
    log_in(client, "client", 103, "Sunny Cafe", "Client")
    assert client.get("/debts").status_code == 403
    assert client.post("/orders/5003/payments", data={"amount": "1000", "method": "Cash"}).status_code == 403
    log_in(client, "user", 4, "Erlan Storekeeper", "Warehouse")
    assert client.get("/debts").status_code == 403
    log_in(client, "user", 2, "Dana Manager", "Manager")
    assert client.get("/debts").status_code == 200
    assert count("SELECT COUNT(*) FROM payments WHERE order_id = 5003") == 0


def test_debt_message_texts():
    ru = kz.debt_message("ru", "Aru Flowers", 15000, [5003, 5004], "Connecta Wholesale")
    kk = kz.debt_message("kk", "Aru Flowers", 15000, [5003], "")
    assert "15 000 ₸" in ru and "№5003, №5004" in ru and ru.endswith("— Connecta Wholesale")
    assert "Сәлеметсіз бе, Aru Flowers!" in kk and "№5003" in kk


def test_working_database_gets_payments_without_losing_data(client):
    run("UPDATE clients SET full_name = 'Aru Flowers (changed on the site)' WHERE client_id = 101")
    conn = db.connect()
    if db.using_postgres():                              # a database made before PAYMENTS existed
        conn.execute_raw("DROP TABLE payments CASCADE")
        conn.execute_raw("DROP FUNCTION payment_rules()")
        conn.execute_raw("DELETE FROM schema_catalog WHERE tbl_name = 'payments' OR name = 'payment_rules'")
    else:
        conn.executescript("DROP TRIGGER payment_not_more_than_owed; DROP TRIGGER no_payment_for_cancelled_order; "
                           "DROP TABLE payments;")
    conn.close()
    db.ensure_db()                                       # as on the next start of the site
    assert count("SELECT COUNT(*) FROM clients WHERE full_name = 'Aru Flowers (changed on the site)'") == 1
    assert money(5001) == (28000, 0) and money(5002) == (126000, 0)
    conn = db.connect()
    try:                                                 # the rules came back with the table
        with pytest.raises(sqlite3.IntegrityError, match="more than the order still owes"):
            db.add_payment(conn, 5001, 1, "Cash", "2026-12-01", None)
    finally:
        conn.close()
    if not db.using_postgres():
        assert count("SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'payments'") == 2
    db.ensure_db()                                       # the second start changes nothing
    assert count("SELECT COUNT(*) FROM payments") == 2


def test_a_fresh_database_is_current_and_not_rebuilt(client):
    # db.ensure_db() runs on every start of the site (wsgi.py): a working database must keep its data
    run("UPDATE clients SET full_name = 'Kept after a restart' WHERE client_id = 101")
    db.ensure_db()
    assert count("SELECT COUNT(*) FROM clients WHERE full_name = 'Kept after a restart'") == 1
    if db.using_postgres():
        import db_pg
        assert db_pg.is_current(db.DATABASE_URL, db.NEWEST)


def test_old_backup_without_payments_gets_them(client, tmp_path, monkeypatch):
    from features import backup
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    conn = db.connect()
    text, _ = backup.dump(conn)
    conn.close()
    old = "\n".join(line for line in text.splitlines() if not line.startswith("INSERT INTO payments "))
    backup.restore(old)
    assert money(5001) == (28000, 0) and count("SELECT COUNT(*) FROM payments") == 2


def test_demo_orders_on_credit(big):
    rows = debts()
    assert len(rows) == 6 and all(r["owed"] > 0 for r in rows)              # business 1: 6 orders on credit
    assert count("SELECT COUNT(*) FROM orders WHERE order_id BETWEEN 7001 AND 7008 AND status = 'Delivered'") == 8
    # every order on credit went New -> Delivered (no Paid step) and is not paid in full
    assert count("SELECT COUNT(*) FROM order_status_history WHERE order_id BETWEEN 7001 AND 7008 "
                 "AND new_status = 'Paid'") == 0
    assert count("SELECT COUNT(*) FROM orders o WHERE o.status IN ('Paid', 'Delivered') AND o.order_id < 7000 AND "
                 "o.total_amount <> (SELECT SUM(amount) FROM payments p WHERE p.order_id = o.order_id)") == 0
    page = big.get("/debts").get_data(as_text=True)
    assert page.count("wa.me/") == 12 and "Owed to us in total" in page


def test_add_debts_to_a_database_in_use(client):
    module = loader()
    module.add(backup=False)
    assert module.add_debts() == 8
    assert count("SELECT COUNT(*) FROM orders") == 162
    assert count("SELECT COUNT(*) FROM payments WHERE payment_id BETWEEN 9001 AND 9999") == 5
    with pytest.raises(SystemExit, match="already used"):
        module.add_debts()
    assert count("SELECT COUNT(*) FROM orders") == 162

"""The bigger demo data (seed/more_demo_data.sql): it loads on SQLite and PostgreSQL, keeps every database rule,
the 3rd business is separate, and seed/add_more_demo_data.py adds it to a database in use without changing old rows."""
import importlib.util
import os

import pytest
from werkzeug.security import check_password_hash

import db
from conftest import count

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def loader():
    spec = importlib.util.spec_from_file_location("add_more_demo_data", os.path.join(ROOT, "seed", "add_more_demo_data.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def big(client, monkeypatch):
    """The database built with the bigger demo data (as on a computer: run.sh, Reset demo data)."""
    monkeypatch.setattr(db, "MORE_DEMO_DATA", True)
    db.reset_db()
    return client


def test_bigger_data_is_loaded(big):
    assert count("SELECT COUNT(*) FROM businesses") == 3
    assert count("SELECT COUNT(*) FROM clients") == 54
    assert count("SELECT COUNT(*) FROM products") == 64
    assert count("SELECT COUNT(*) FROM orders") == 162          # 154 + 8 orders on credit (seed/demo_debts.sql)
    assert count("SELECT COUNT(*) FROM order_items") >= 300


def test_every_order_total_is_the_sum_of_its_lines(big):
    assert count("SELECT COUNT(*) FROM orders o WHERE total_amount <> "
                 "(SELECT SUM(quantity * unit_price) FROM order_items i WHERE i.order_id = o.order_id)") == 0


def test_every_order_has_its_status_history(big):
    assert count("SELECT COUNT(*) FROM orders o WHERE NOT EXISTS "
                 "(SELECT 1 FROM order_status_history h WHERE h.order_id = o.order_id AND h.old_status IS NULL)") == 0
    assert count("SELECT COUNT(*) FROM orders o WHERE status <> (SELECT h.new_status FROM order_status_history h "
                 "WHERE h.order_id = o.order_id ORDER BY h.history_id DESC LIMIT 1)") == 0


def test_print_house_stays_empty_and_businesses_are_apart(big):
    assert count("SELECT COUNT(*) FROM clients WHERE business_id = 2") == 0
    assert count("SELECT COUNT(*) FROM orders o JOIN clients c ON c.client_id = o.client_id "
                 "JOIN order_items i ON i.order_id = o.order_id JOIN products p ON p.product_id = i.product_id "
                 "WHERE p.business_id <> c.business_id") == 0
    html = big.get("/clients").get_data(as_text=True)          # demo mode = business 1
    assert "Asel Mini-Market" in html and "Sapa Dental Clinic" not in html


def test_pages_work_with_the_bigger_data(big):
    for url in ("/", "/orders", "/clients", "/tasks", "/reports", "/orders/history", "/orders/6001"):
        assert big.get(url).status_code == 200, url


def test_add_to_a_database_in_use_keeps_old_rows_and_hides_demo_passwords(client):
    conn = db.connect()
    conn.execute("UPDATE users SET password_hash = 'changed-on-the-site' WHERE user_id = 1")
    conn.close()
    add = loader()
    assert add.add(backup=False) > 0
    assert count("SELECT COUNT(*) FROM orders") == 154
    assert count("SELECT COUNT(*) FROM users WHERE user_id = 1 AND password_hash = 'changed-on-the-site'") == 1
    conn = db.connect()
    hashes = [r[0] for r in conn.execute("SELECT password_hash FROM users WHERE user_id BETWEEN 11 AND 15")]
    conn.close()
    assert len(hashes) == 5 and not any(check_password_hash(h, "demo1234") for h in hashes)


def test_adding_twice_changes_nothing(client):
    add = loader()
    add.add(backup=False)
    with pytest.raises(SystemExit, match="already used"):
        add.add(backup=False)
    assert count("SELECT COUNT(*) FROM orders") == 154

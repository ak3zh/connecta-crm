"""Checks for backups (Dias): make, list, download, restore (all or nothing), only the Admin."""
import os

import pytest

import db
from conftest import count
from features import backup


@pytest.fixture
def admin(client, tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    with client.session_transaction() as s:
        s["login"] = {"kind": "user", "id": 1, "name": "Aida Owner", "role": "Admin"}
    return client


def run(sql):
    conn = db.connect()
    conn.execute(sql)
    conn.close()


def test_backup_has_every_row(admin):
    path, rows = backup.make_backup()
    text = open(path, encoding="utf-8").read()
    assert rows == count("SELECT COUNT(*) FROM businesses") + count("SELECT COUNT(*) FROM business_members") + \
        count("SELECT COUNT(*) FROM orders") + count("SELECT COUNT(*) FROM order_items") + \
        count("SELECT COUNT(*) FROM users") + count("SELECT COUNT(*) FROM clients") + \
        count("SELECT COUNT(*) FROM products") + count("SELECT COUNT(*) FROM order_status_history") + \
        count("SELECT COUNT(*) FROM tasks") + count("SELECT COUNT(*) FROM audit_log") + \
        count("SELECT COUNT(*) FROM payments") + count("SELECT COUNT(*) FROM suppliers")
    assert "INSERT INTO payments (payment_id, order_id" in text
    assert "INSERT INTO suppliers (supplier_id, business_id" in text and "'Almaty Flower Market'" in text
    assert "INSERT INTO orders (order_id, client_id" in text and "'Aru Flowers'" in text


def test_restore_puts_the_old_data_back(admin):
    admin.post("/backups/make")
    name = backup.backups()[0]["name"]
    run("UPDATE products SET stock_quantity = 1 WHERE product_id = 1")
    run("UPDATE clients SET deleted_at = '2026-11-27 10:00' WHERE client_id = 101")   # soft deleted, has orders
    assert admin.post(f"/backups/{name}/restore", data={"confirm": "no"}).status_code == 302
    assert count("SELECT stock_quantity FROM products WHERE product_id = 1") == 1     # not confirmed: nothing done
    admin.post(f"/backups/{name}/restore", data={"confirm": "RESTORE"})
    assert count("SELECT stock_quantity FROM products WHERE product_id = 1") == 40
    assert count("SELECT COUNT(*) FROM clients WHERE deleted_at IS NOT NULL") == 0
    assert len(backup.backups()) == 2                           # + the safety backup made before the restore


def test_restore_of_a_soft_deleted_client_with_orders_works(admin):
    run("UPDATE clients SET deleted_at = '2026-11-27 10:00' WHERE client_id = 101")
    path, _ = backup.make_backup()
    backup.restore(open(path, encoding="utf-8").read())        # the trigger comes after the rows: no rejection
    assert count("SELECT COUNT(*) FROM orders WHERE client_id = 101") == 2
    assert count("SELECT COUNT(*) FROM sqlite_master WHERE type = 'trigger'") >= 7   # the rules are back too


def test_a_broken_backup_changes_nothing(admin):
    path, _ = backup.make_backup()
    with open(path, "a", encoding="utf-8") as f:
        f.write("INSERT INTO products (product_id, product_name, price, stock_quantity, barcode) "
                "VALUES (9, 'Bad', -5, 1, '2000000000091');\n")       # CHECK price > 0 fails
    run("UPDATE products SET stock_quantity = 2 WHERE product_id = 1")
    with pytest.raises(Exception):
        backup.restore(open(path, encoding="utf-8").read())
    assert count("SELECT stock_quantity FROM products WHERE product_id = 1") == 2     # the old database stays


def test_only_the_admin_and_only_our_files(admin, client):
    admin.post("/backups/make")
    name = backup.backups()[0]["name"]
    assert admin.get(f"/backups/{name}").status_code == 200
    assert admin.get("/backups/..%2Fconnecta.db").status_code == 404
    assert b"Make a backup now" in admin.get("/backups").data
    with client.session_transaction() as s:
        s["login"] = {"kind": "user", "id": 2, "name": "Dana Manager", "role": "Manager"}
    assert client.get("/backups").status_code == 403 and client.post("/backups/make").status_code == 403
    assert client.get(f"/backups/{name}").status_code == 403


def test_keeps_only_the_newest(admin, monkeypatch):
    monkeypatch.setattr(backup, "KEEP", 2)
    folder = backup.folder()
    for n in range(3):
        open(os.path.join(folder, f"connecta_2026-01-0{n + 1}_10-00-00.sql"), "w").write("-- old\n")
    backup.make_backup()
    assert len(backup.backups()) == 2

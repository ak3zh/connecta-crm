"""Made for Kazakhstan (src/kz.py): BIN / IIN check, the sum in words, WhatsApp texts in Russian and Kazakh,
the demo Kaspi QR, and "Who to call today" on the Home page."""
import io
import sqlite3
import zipfile
from datetime import date
from urllib.parse import unquote

import pytest

import app as crm
import db
import kz
from conftest import count, sqlite_only
from test_more_demo_data import big, loader  # noqa: F401  (big: the database with the bigger demo data)


def run(sql, *params):
    conn = db.connect()
    conn.execute(sql, params)
    conn.close()


# ----- BIN / IIN -----

def test_bin_check_digit():
    assert kz.bin_is_valid("180340012346") and kz.bin_is_valid("151140025675") and kz.bin_is_valid("200640038911")
    assert not kz.bin_is_valid("180340012347")       # the last digit is wrong
    assert not kz.bin_is_valid("18034001234")        # 11 digits
    assert not kz.bin_is_valid("18034001234x") and not kz.bin_is_valid("") and not kz.bin_is_valid(None)
    assert not kz.bin_is_valid("190940007770")       # both sums give 10: no check digit is possible


def test_the_database_checks_the_bin(client):
    """The CHECK rule clients_bin_check gives the same answer as kz.bin_is_valid (SQLite and PostgreSQL)."""
    assert count("SELECT COUNT(*) FROM clients WHERE bin IS NOT NULL") == 3          # the 3 sample companies
    for value in ("180340012346", "151140025675"):
        run("UPDATE clients SET bin = ? WHERE client_id = 104", value)
    for value in ("180340012347", "18034001234", "18034001234x", "190940007770"):
        with pytest.raises(sqlite3.IntegrityError, match="clients_bin_check"):
            run("UPDATE clients SET bin = ? WHERE client_id = 104", value)
    run("UPDATE clients SET bin = NULL WHERE client_id = 104")                        # a person without BIN: fine


def test_add_client_with_a_bin(client):
    base = {"full_name": "Altyn Bakery", "phone": "+77010000077", "company_name": "Altyn LLP", "assigned_user_id": "2"}
    page = client.post("/clients/new", data=dict(base, bin="180340012347")).get_data(as_text=True)
    assert "BIN / IIN is not valid" in page and count("SELECT COUNT(*) FROM clients WHERE phone = '+77010000077'") == 0
    client.post("/clients/new", data=dict(base, bin="200640038911"))
    assert count("SELECT COUNT(*) FROM clients WHERE phone = '+77010000077' AND bin = '200640038911'") == 1
    card = client.get("/clients/101").get_data(as_text=True)
    assert "180340012346" in card and "BIN / IIN" in card


@sqlite_only
def test_bin_column_is_added_to_an_old_database(client):
    """A working database made before CLIENTS.bin existed: the column is ADDED (ALTER TABLE), the data stays."""
    conn = db.connect()
    conn.executescript("PRAGMA foreign_keys = OFF; ALTER TABLE clients DROP COLUMN bin;")
    conn.close()
    run("UPDATE orders SET total_amount = 99999 WHERE order_id = 5001")               # a change made on the site
    db.ensure_db()
    assert count("SELECT total_amount FROM orders WHERE order_id = 5001") == 99999      # kept: nothing was rebuilt
    with pytest.raises(sqlite3.IntegrityError, match="clients_bin_check"):
        run("UPDATE clients SET bin = '180340012347' WHERE client_id = 101")
    filled = loader().add_bins()                                                       # the demo BINs (--bins)
    assert filled == 3 and count("SELECT bin FROM clients WHERE client_id = 101") == "180340012346"


# ----- the sum in words -----

@pytest.mark.parametrize("amount, ru, kk", [
    (0, "Ноль тенге 00 тиын", "Нөл теңге 00 тиын"),
    (21500, "Двадцать одна тысяча пятьсот тенге 00 тиын", "Жиырма бір мың бес жүз теңге 00 тиын"),
    (56900, "Пятьдесят шесть тысяч девятьсот тенге 00 тиын", "Елу алты мың тоғыз жүз теңге 00 тиын"),
    (191500, "Сто девяносто одна тысяча пятьсот тенге 00 тиын", "Жүз тоқсан бір мың бес жүз теңге 00 тиын"),
    (2345678, "Два миллиона триста сорок пять тысяч шестьсот семьдесят восемь тенге 00 тиын",
     "Екі миллион үш жүз қырық бес мың алты жүз жетпіс сегіз теңге 00 тиын"),
    (12500.5, "Двенадцать тысяч пятьсот тенге 50 тиын", "Он екі мың бес жүз теңге 50 тиын"),
])
def test_amount_in_words(amount, ru, kk):
    assert kz.amount_in_words(amount) == ru and kz.amount_in_words(amount, "kk") == kk


# ----- QR code -----

def test_qr_code_structure():
    """Version 1 for a short text (21 x 21), bigger for a long one; the 3 finder squares are in the corners."""
    small, big_code = kz.qr_matrix("Connecta"), kz.qr_matrix("x" * 150)
    assert len(small) == 21 and len(big_code) == 49
    for m in (small, big_code):
        n = len(m)
        for x0, y0 in ((0, 0), (n - 7, 0), (0, n - 7)):
            ring = [m[y0][x0 + i] for i in range(7)] + [m[y0 + 6][x0 + i] for i in range(7)]
            assert all(ring) and m[y0 + 3][x0 + 3] and not m[y0 + 1][x0 + 1]
    assert kz.qr_matrix("Connecta") == small                                            # the same text -> the same code
    assert kz.qr_png("Connecta").startswith(b"\x89PNG\r\n\x1a\n") and kz.qr_svg("Connecta").startswith("<svg")


# ----- the order page and the invoice -----

def test_order_page_has_whatsapp_texts_words_and_qr(client):
    page = client.get("/orders/5001").get_data(as_text=True)
    assert "Двадцать восемь тысяч тенге 00 тиын" in page and "Жиырма сегіз мың теңге 00 тиын" in page
    links = [unquote(part.split('"')[0]) for part in page.split('href="https://wa.me/77010000001?text=')[1:]]
    assert any(text.startswith("Здравствуйте, Aru Flowers! Ваш заказ №5001") for text in links)
    assert any(text.startswith("Сәлеметсіз бе, Aru Flowers!") and "№5001" in text for text in links)
    assert "Pay with Kaspi QR (demo)" in page and 'aria-label="QR code"' in page


def test_invoice_has_the_sum_in_words_and_the_qr(client):
    text = client.get("/orders/5001/invoice.txt").get_data().decode("utf-8-sig")
    assert "Двадцать восемь тысяч тенге 00 тиын" in text and "BIN/IIN: 180340012346" in text
    word = zipfile.ZipFile(io.BytesIO(client.get("/orders/5001/invoice.docx").get_data()))
    document = word.read("word/document.xml").decode("utf-8")
    assert "Сома жазбаша: Жиырма сегіз мың теңге 00 тиын" in document and 'r:embed="rId2"' in document
    assert word.read("word/media/kaspi_qr.png").startswith(b"\x89PNG")
    assert "image/png" in word.read("[Content_Types].xml").decode()


def test_database_rejects_a_wrong_bin(client):
    conn = db.connect()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="clients_bin_check"):
            conn.execute("UPDATE clients SET bin = '180340012347' WHERE client_id = 101")
    finally:
        conn.close()
    assert count("SELECT COUNT(*) FROM clients WHERE bin = '180340012346'") == 1     # ROLLBACK: nothing changed


# ----- who to call today -----

def test_who_to_call_today(big):
    conn = db.connect()
    late = crm.clients_to_call(conn, 1, today=date(2026, 12, 8), limit=50)
    conn.close()
    assert late, "with 150 demo orders some regular clients are late"
    for c in late:
        assert c["orders"] >= 2 and c["since"] >= c["usual"] * 1.25 and c["since"] - c["usual"] >= 3
    assert [c["ratio"] for c in late] == sorted((c["ratio"] for c in late), reverse=True)    # the most late first
    page = big.get("/").get_data(as_text=True)
    assert "Who to call today" in page and "https://wa.me/" in page
    first = late[0]["name"].replace("'", "&#39;")
    assert first in page.split("Who to call today")[1].split("Orders by status")[0]


def test_who_to_call_rule_on_a_small_example(client):
    """Aru Flowers (sample data): orders 5001 on 12 October and 5004 on 22 October – usual gap 10 days.
    On 30 October she is not late yet (8 days); on 5 November she is (14 days)."""
    conn = db.connect()
    on_30 = [c["name"] for c in crm.clients_to_call(conn, 1, today=date(2026, 10, 30))]
    on_5 = crm.clients_to_call(conn, 1, today=date(2026, 11, 5))
    conn.close()
    assert "Aru Flowers" not in on_30
    aru = next(c for c in on_5 if c["name"] == "Aru Flowers")
    assert aru["usual"] == 10 and aru["since"] == 14 and aru["orders"] == 2

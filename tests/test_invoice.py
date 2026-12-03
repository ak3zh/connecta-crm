"""Checks for the invoice ("накладная") of an order – Aslanbek: a Word file and a text file, made from the database."""
import io
import zipfile

import app as crm
import db


def log_in(client, login="dana@example.kz"):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/staff", data={"email": login, "password": "demo1234"})


def word_text(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.namelist(), z.read("word/document.xml").decode("utf-8")


def test_order_page_has_the_two_buttons(client):
    page = client.get("/orders/5001").get_data(as_text=True)
    assert "/orders/5001/invoice.docx" in page and "/orders/5001/invoice.txt" in page


def test_text_invoice(client):
    answer = client.get("/orders/5001/invoice.txt")
    assert answer.status_code == 200
    assert answer.headers["Content-Disposition"] == 'attachment; filename="invoice_5001.txt"'
    data = answer.data
    assert data.startswith("﻿".encode("utf-8"))              # the BOM: Notepad shows ₸ correctly
    text = data.decode("utf-8-sig")
    assert "\r\n" in text
    for words in ("INVOICE (DELIVERY NOTE) No. 5001", "Seller:    Connecta Wholesale",
                  "Buyer:     Aru Flowers (Aru Flowers LLP)", "Phone:     +7 701 000 00 01", "Manager:   Dana Manager",
                  "Roses (pack of 25)", "Gift box", "25 000 ₸", "28 000 ₸", "Items: 3, lines: 2", "Received by"):
        assert words in text, words


def test_word_invoice_is_a_real_docx(client):
    answer = client.get("/orders/5001/invoice.docx")
    assert answer.status_code == 200
    assert answer.mimetype == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert answer.headers["Content-Disposition"] == 'attachment; filename="invoice_5001.docx"'
    names, xml = word_text(answer.data)
    assert {"[Content_Types].xml", "_rels/.rels", "word/document.xml", "word/styles.xml"} <= set(names)
    for words in ("5001", "Connecta Wholesale", "Aru Flowers", "Roses (pack of 25)", "Gift box", "28 000 ₸", "<w:tbl>"):
        assert words in xml, words


def test_special_characters_do_not_break_the_word_file(client):
    conn = db.connect()
    conn.execute("UPDATE clients SET company_name = 'Tom & Jerry <Flowers>' WHERE client_id = 101")
    conn.close()
    _, xml = word_text(client.get("/orders/5001/invoice.docx").data)
    assert "Tom &amp; Jerry &lt;Flowers&gt;" in xml


def test_invoice_has_the_same_total_as_the_database(client):
    conn = db.connect()
    total = conn.execute("SELECT total_amount FROM orders WHERE order_id = 5002").fetchone()[0]
    conn.close()
    text = client.get("/orders/5002/invoice.txt").data.decode("utf-8-sig")
    assert f"{total:,.0f} ₸".replace(",", " ") in text and "Car oil 5L" in text


def test_unknown_order_is_404(client):
    assert client.get("/orders/9999/invoice.docx").status_code == 404
    assert client.get("/orders/9999/invoice.txt").status_code == 404


def test_client_downloads_only_his_own_invoice(client):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/client", data={"phone": "+77010000001", "password": "demo1234"})   # Aru Flowers
    assert client.get("/orders/5001/invoice.txt").status_code == 200
    assert client.get("/orders/5002/invoice.txt").status_code == 403    # the order of Nurlan Auto
    assert client.get("/orders/5002/invoice.docx").status_code == 403


def test_another_business_does_not_see_the_invoice(client):
    log_in(client, "owner@example.kz")
    client.post("/business/switch", data={"business_id": 2})
    assert client.get("/orders/5001/invoice.docx").status_code == 404
    assert client.get("/orders/5001/invoice.txt").status_code == 404


def test_invoice_needs_a_login(client):
    crm.app.config["DEMO_MODE"] = False
    assert client.get("/orders/5001/invoice.txt").status_code == 302

"""Invoice (delivery note, "накладная") – Aslanbek (Application & Development).

On the order page: two buttons
  - "Invoice (Word)"  -> invoice_5001.docx: a real Word file (opens in Word, Pages, Google Docs, LibreOffice);
  - "Invoice (text)"  -> invoice_5001.txt: a plain text file (any editor, can be printed or sent in a chat).
What is inside: the number and date, the seller (the business of the order), the buyer (client, company, phone),
the manager, a table of the order lines (product, quantity, price, sum), the total, the status, and lines for
the signatures "Given by" / "Received by". VAT (Database 3.0): a business that pays VAT gets the line
"including VAT 16%" under the total (db.vat_in). Made for Kazakhstan (kz.py): the total in words in Russian and Kazakh
("Пятьдесят шесть тысяч девятьсот тенге 00 тиын"), and in the Word file a demo Kaspi QR picture with the sum.

Everything comes from the database: ORDERS + CLIENTS + USERS + ORDER_ITEMS + PRODUCTS (+ BUSINESSES, 2.9),
the same numbers as on the order page. Nothing is saved: the file is made at the moment of the click.
A .docx file is a ZIP with a few XML files inside; we write them with the Python standard library
(zipfile), so no new library has to be installed.

Who may download: staff of the business of the order; a client – only an invoice of HIS OWN order.
"""
import io
import zipfile
from datetime import date
from xml.sax.saxutils import escape

from flask import Blueprint, abort, Response, session, url_for

import db
import kz

bp = Blueprint("invoice", __name__)

try:
    from features import access
    access.CLIENT_OPEN.update({"invoice.docx", "invoice.text"})    # a client: only his own order (checked below)
except (ImportError, AttributeError):
    pass

ORDER_SQL = """SELECT o.order_id, o.order_date, o.delivery_date, o.status, o.total_amount, o.client_id,
       c.full_name AS client, c.company_name, c.phone, c.email, c.business_id, c.bin,
       u.full_name AS manager, u.email AS manager_email
FROM orders o
JOIN clients c ON c.client_id = o.client_id
JOIN users u   ON u.user_id = o.user_id
WHERE o.order_id = ?"""

LINES_SQL = """SELECT p.product_name, p.barcode, oi.quantity, oi.unit_price, oi.quantity * oi.unit_price AS line_total
FROM order_items oi JOIN products p ON p.product_id = oi.product_id
WHERE oi.order_id = ? ORDER BY oi.order_item_id"""


def money(value):
    return f"{value:,.0f} ₸".replace(",", " ")       # 126 000 ₸ – the Kazakh way to write thousands


def money_tiyn(value):
    return f"{value:,.2f} ₸".replace(",", " ").replace(".", ",")    # 68 248,28 ₸ – VAT has tiyn


def vat_line(order):
    """'including VAT 16%: 68 248,28 ₸' for a business that pays VAT (BUSINESSES.vat_payer), else ''."""
    return f"including VAT {db.VAT_RATE}% / в т.ч. НДС {db.VAT_RATE}%: {money_tiyn(order['vat'])}" if order.get("vat") else ""


def phone(value):
    value = value or ""
    if len(value) == 12 and value.startswith("+7"):
        return f"{value[:2]} {value[2:5]} {value[5:8]} {value[8:10]} {value[10:]}"
    return value


def load(order_id):
    """The order and its lines, or 404 / 403 for a person who may not see it."""
    conn = db.connect()
    order = conn.execute(ORDER_SQL, (order_id,)).fetchone()
    if order is None:
        conn.close()
        abort(404)
    login = session.get("login") or {}
    if login.get("kind") == "client" and order["client_id"] != login.get("id"):
        conn.close()
        abort(403)                                   # another client's order
    if login.get("kind") != "client" and order["business_id"] != db.business_id():
        conn.close()
        abort(404)                                   # an order of another business (2.9)
    try:
        seller = conn.execute("SELECT name FROM businesses WHERE business_id = ?", (order["business_id"],)).fetchone()
    except Exception:                                # noqa: BLE001 – an old database without BUSINESSES
        seller = None
    lines = conn.execute(LINES_SQL, (order_id,)).fetchall()
    order = dict(order)
    order["vat"] = db.vat_in(order["total_amount"]) if db.is_vat_payer(conn, order["business_id"]) else None
    conn.close()
    return order, lines, (seller[0] if seller else "Connecta CRM")


def file_response(data, name, mimetype):
    return Response(data, mimetype=mimetype,
                    headers={"Content-Disposition": f'attachment; filename="{name}"', "Cache-Control": "no-store"})


# ---------- plain text ----------

def as_text(order, lines, seller):
    width = 78
    rows = [f"INVOICE (DELIVERY NOTE) No. {order['order_id']}".center(width),
            f"from {order['order_date']}".center(width), "",
            f"Seller:    {seller}",
            f"Buyer:     {order['client']}" + (f" ({order['company_name']})" if order["company_name"] else ""),
            f"Phone:     {phone(order['phone'])}" + (f"        BIN/IIN: {order['bin']}" if order["bin"] else ""),
            f"Manager:   {order['manager']}",
            f"Delivery:  {order['delivery_date']}        Status: {order['status']}", "",
            "-" * width,
            f"{'No':>3}  {'Product':<34}{'Qty':>6}{'Price':>15}{'Sum':>17}",
            "-" * width]
    for n, line in enumerate(lines, start=1):
        rows.append(f"{n:>3}  {line['product_name'][:34]:<34}{line['quantity']:>6}"
                    f"{money(line['unit_price']):>15}{money(line['line_total']):>17}")
    rows += ["-" * width, f"{'TOTAL:':>58}{money(order['total_amount']):>20}"]
    if order.get("vat"):
        rows.append(f"{'including VAT ' + str(db.VAT_RATE) + '% / в т.ч. НДС:':>58}{money_tiyn(order['vat']):>20}")
    rows += [f"Items: {sum(line['quantity'] for line in lines)}, lines: {len(lines)}", "",
             "Amount in words / Сумма прописью / Сома жазбаша:",
             "  " + kz.amount_in_words(order["total_amount"], "ru"),
             "  " + kz.amount_in_words(order["total_amount"], "kk"), "",
             "Given by:    ____________________        Received by: ____________________", "",
             f"Made by Connecta CRM on {date.today():%d.%m.%Y}"]
    return "\r\n".join(rows) + "\r\n"                # \r\n: opens well in Windows Notepad too


@bp.route("/orders/<int:order_id>/invoice.txt")
def text(order_id):
    order, lines, seller = load(order_id)
    # UTF-8 with a BOM, so Notepad shows "₸" and Russian / Kazakh names correctly
    data = "﻿" + as_text(order, lines, seller)
    return file_response(data.encode("utf-8"), f"invoice_{order_id}.txt", "text/plain; charset=utf-8")


# ---------- Word (.docx) ----------

def paragraph(text, bold=False, size=None, align=None, space_after=120):
    props = []
    if align:
        props.append(f'<w:jc w:val="{align}"/>')
    props.append(f'<w:spacing w:after="{space_after}"/>')
    run = []
    if bold:
        run.append("<w:b/>")
    if size:
        run.append(f'<w:sz w:val="{size}"/>')
    return (f"<w:p><w:pPr>{''.join(props)}</w:pPr><w:r><w:rPr>{''.join(run)}</w:rPr>"
            f'<w:t xml:space="preserve">{escape(str(text))}</w:t></w:r></w:p>')


def cell(text, width, bold=False, align=None, shade=None):
    shading = f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shading}</w:tcPr>'
            f"{paragraph(text, bold=bold, align=align, space_after=0)}</w:tc>")


WIDTHS = [600, 4300, 900, 1700, 1900]                # the 5 columns, in 1/20 of a point (A4 text width ≈ 9400)


def table(lines, total, vat=None):
    border = "".join(f'<w:{side} w:val="single" w:sz="6" w:space="0" w:color="999999"/>'
                     for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in WIDTHS)
    head = "".join(cell(t, w, bold=True, align=a, shade="E8EEF9") for t, w, a in
                   zip(["No", "Product", "Qty", "Price", "Sum"], WIDTHS, [None, None, "right", "right", "right"]))
    rows = [f"<w:tr>{head}</w:tr>"]
    for n, line in enumerate(lines, start=1):
        values = [n, line["product_name"], line["quantity"], money(line["unit_price"]), money(line["line_total"])]
        rows.append("<w:tr>" + "".join(cell(v, w, align=a) for v, w, a in
                                       zip(values, WIDTHS, [None, None, "right", "right", "right"])) + "</w:tr>")
    rows.append("<w:tr>" + cell("", WIDTHS[0]) + cell("TOTAL", WIDTHS[1], bold=True) + cell("", WIDTHS[2])
                + cell("", WIDTHS[3]) + cell(money(total), WIDTHS[4], bold=True, align="right") + "</w:tr>")
    if vat:
        rows.append("<w:tr>" + cell("", WIDTHS[0]) + cell(f"including VAT {db.VAT_RATE}% / в т.ч. НДС", WIDTHS[1])
                    + cell("", WIDTHS[2]) + cell("", WIDTHS[3]) + cell(money_tiyn(vat), WIDTHS[4], align="right") + "</w:tr>")
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{sum(WIDTHS)}" w:type="dxa"/><w:tblBorders>{border}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/>'          # fixed: every program keeps the column widths
            f'<w:tblCellMar><w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar>'
            f"</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>")


QR_SIZE = 1097280                                   # 1.2 inch in EMU (914400 EMU = 1 inch)


def picture(rel_id, size):
    """A picture in the text (word/media/...): the standard DrawingML of Word."""
    return (f'<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{size}" cy="{size}"/>'
            f'<wp:docPr id="1" name="Kaspi QR"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            f'<pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="kaspi_qr.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rel_id}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{size}" cy="{size}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            f'</wp:inline></w:drawing></w:r></w:p>')


def as_docx(order, lines, seller):
    buyer = order["client"] + (f" ({order['company_name']})" if order["company_name"] else "")
    body = [paragraph(f"INVOICE (DELIVERY NOTE) No. {order['order_id']}", bold=True, size=32, align="center"),
            paragraph(f"from {order['order_date']}", align="center", space_after=240),
            paragraph(f"Seller: {seller}", bold=True),
            paragraph(f"Buyer: {buyer}" + (f"    BIN / IIN: {order['bin']}" if order["bin"] else "")),
            paragraph(f"Phone: {phone(order['phone'])}" + (f"    E-mail: {order['email']}" if order["email"] else "")),
            paragraph(f"Manager: {order['manager']}"),
            paragraph(f"Delivery date: {order['delivery_date']}    Status: {order['status']}", space_after=240),
            table(lines, order["total_amount"], order.get("vat")),
            paragraph("", space_after=120),
            paragraph(f"Items: {sum(line['quantity'] for line in lines)}, lines: {len(lines)}. "
                      f"Total to pay: {money(order['total_amount'])}." + (f" {vat_line(order)}." if order.get("vat") else
                                                                         " Without VAT."), bold=True),
            paragraph("Amount in words: " + kz.amount_in_words(order["total_amount"], "ru"), space_after=0),
            paragraph("Сома жазбаша: " + kz.amount_in_words(order["total_amount"], "kk"), space_after=240),
            picture("rId2", QR_SIZE),
            paragraph("Kaspi QR (DEMO): a real Kaspi QR is given to the shop by Kaspi Pay. This code shows the "
                      "invoice number and the sum.", size=16, space_after=480),
            paragraph("Given by: ______________________            Received by: ______________________",
                      space_after=480),
            paragraph(f"Made by Connecta CRM on {date.today():%d.%m.%Y}", size=16)]
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
                ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
                ' xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
                ' xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>'
                + "".join(body) +
                '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'          # A4
                '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="708" w:footer="708" w:gutter="0"/>'
                "</w:sectPr></w:body></w:document>")
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial" w:eastAsia="Arial"/>'
              '<w:sz w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault></w:docDefaults></w:styles>')
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="xml" ContentType="application/xml"/>'
                     '<Default Extension="png" ContentType="image/png"/>'
                     '<Override PartName="/word/document.xml" '
                     'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                     '<Override PartName="/word/styles.xml" '
                     'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="word/document.xml"/></Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
                'Target="styles.xml"/>'
                '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                'Target="media/kaspi_qr.png"/></Relationships>')
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", document)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        z.writestr("word/media/kaspi_qr.png", kz.qr_png(kz.kaspi_demo_text(seller, order["order_id"], order["total_amount"])))
    return buffer.getvalue()


@bp.route("/orders/<int:order_id>/invoice.docx")
def docx(order_id):
    order, lines, seller = load(order_id)
    return file_response(as_docx(order, lines, seller), f"invoice_{order_id}.docx",
                         "application/vnd.openxmlformats-officedocument.wordprocessingml.document")


@bp.app_context_processor
def invoice_links():
    """The order page shows the two buttons only when this file is there (invoice_url is defined)."""
    return {"invoice_url": lambda order_id, kind="docx": url_for("invoice.docx" if kind == "docx" else "invoice.text",
                                                                 order_id=order_id)}

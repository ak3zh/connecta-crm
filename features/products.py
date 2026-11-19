"""Add product – Danil (Testing, Analytics & Integration).

Goal: it must be impossible to save a product with price 0 (or less).
We do NOT check the price in Python. The database rule CHECK (price > 0) rejects it,
so the data stays correct even if someone sends the form in another way.
"""
import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, url_for

import db

bp = Blueprint("products", __name__)
# No menu link any more: products are now created on the Warehouse page (warehouse.py).
# This page stays as the simple open demo of CHECK (price > 0).


@bp.route("/products/new", methods=["GET", "POST"])
def add_product():
    form = {"product_name": "", "price": "", "stock_quantity": "0"}
    error = None
    if request.method == "POST":
        form = request.form.to_dict()
        conn = db.connect()
        product_id = conn.execute("SELECT COALESCE(MAX(product_id), 0) + 1 FROM products").fetchone()[0]
        try:
            # An empty field becomes NULL, so the NOT NULL rule can reject it
            # The barcode is made automatically: 200 + product id + check digit (db.new_barcode)
            conn.execute("INSERT INTO products (product_id, product_name, price, stock_quantity, barcode) "
                         "VALUES (?, ?, ?, ?, ?)",
                         (product_id, form.get("product_name", "").strip() or None,
                          form.get("price") or None, form.get("stock_quantity") or None, db.new_barcode(product_id)))
            flash(f"Product {product_id} saved: 1 row in PRODUCTS.", "ok")
            return redirect(url_for("tables") + "#products")
        except sqlite3.IntegrityError as e:
            if "price > 0" in str(e):
                error = "CHECK rule: price must be greater than 0. A product cannot cost 0 or less."
            elif "stock_quantity >= 0" in str(e):
                error = "CHECK rule: stock cannot be negative (stock_quantity >= 0)."
            else:
                error = "NOT NULL rule: name, price and stock are required."
            error += f" SQLite error: {e}. Nothing was saved."
        finally:
            conn.close()
    return render_template("add_product.html", form=form, error=error)

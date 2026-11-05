"""Checks for "Add product" (Danil): a product with price 0 or less is never saved."""
from conftest import count


def test_price_zero_and_negative_are_rejected(client):
    for price in ["0", "-100"]:
        page = client.post("/products/new", data={"product_name": "Free sample", "price": price,
                                                   "stock_quantity": "5"}).get_data(as_text=True)
        assert "price must be greater than 0" in page and "Nothing was saved" in page, price
    assert count("SELECT COUNT(*) FROM products") == 4                 # still only the 4 sample products


def test_empty_name_is_rejected(client):
    page = client.post("/products/new", data={"product_name": " ", "price": "500",
                                               "stock_quantity": "5"}).get_data(as_text=True)
    assert "NOT NULL rule" in page and count("SELECT COUNT(*) FROM products") == 4


def test_real_product_is_saved(client):
    client.post("/products/new", data={"product_name": "Chocolate box", "price": "5000", "stock_quantity": "12"})
    assert count("SELECT COUNT(*) FROM products WHERE product_name = 'Chocolate box' AND price = 5000") == 1
    assert client.get("/products/new").status_code == 200

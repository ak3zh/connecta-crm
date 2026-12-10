"""Discount simulator on the order (deal) card: templates/order.html + static/deal_sim.js."""
import json
import os
import shutil
import subprocess

import pytest

import app as crm
import db

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM_JS = os.path.join(ROOT, "src", "static", "deal_sim.js")


def text(response):
    return response.get_data(as_text=True)


def run_js(code):
    """Run the formulas of deal_sim.js in Node (the same file the page loads). No Node: the test is skipped."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is not installed")
    script = f"const sim = require({json.dumps(SIM_JS)});\nconsole.log(JSON.stringify(({code})));"
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=20, check=True)
    return json.loads(out.stdout)


def test_the_example_from_the_task():
    # price 200 000 ₸, cost 140 000 ₸, minimum profit 30 000 ₸ (all in tiyn: × 100)
    r = run_js("""[100, 150, 200].map(d => sim.simulate(20000000, 14000000, 3000000, d))""")
    ten, fifteen, twenty = r
    assert ten["final"] == 18000000 and ten["profit"] == 4000000 and not ten["below"]      # 10%: 180 000 / 40 000
    assert ten["maxTenths"] == 150                                                       # max discount 15%
    assert fifteen["profit"] == 3000000 and not fifteen["below"]                         # 15% is still allowed
    assert twenty["final"] == 16000000 and twenty["profit"] == 2000000                   # 20%: 160 000 / 20 000
    assert twenty["below"] and twenty["shortfall"] == 1000000                            # 10 000 ₸ short


def test_max_discount_is_rounded_down_to_the_step():
    # (1 − (100 000 + 0) / 300 000) × 100 = 66.666…% -> 66.6% (66.7% would go under the minimum)
    r = run_js("""[sim.maxDiscountTenths(30000000, 10000000, 0),
                   sim.simulate(30000000, 10000000, 0, 666).below,
                   sim.simulate(30000000, 10000000, 0, 667).below]""")
    assert r == [666, False, True]


def test_no_discount_is_already_below_the_minimum():
    r = run_js("""sim.simulate(10000000, 9000000, 2000000, 0)""")           # 100 000 − 90 000 < 20 000
    assert r["neverOk"] and r["maxTenths"] is None and r["below"] and r["shortfall"] == 1000000


def test_zero_cost_and_zero_minimum_allow_100_percent():
    assert run_js("""sim.maxDiscountTenths(500000, 0, 0)""") == 1000


def test_numbers_typed_by_people():
    r = run_js("""["200 000", "200,000", "200,000.50", "10,5", "10.5", "", "abc", "-5", "15%"].map(sim.parseNumber)""")
    assert r[:5] == [200000, 200000, 200000.5, 10.5, 10.5]
    assert r[5] is None and r[6] is None                                      # "" and NaN (JSON: null)
    assert r[7] == -5 and r[8] == 15


def test_order_card_has_the_simulator_with_its_cost(client):
    page = text(client.get("/orders/5001"))
    assert 'data-deal-sim' in page and "deal_sim.js" in page
    assert 'data-sim="price" inputmode="decimal"' in page and 'value="28000"' in page          # the order total
    assert 'value="19900"' in page                                  # 2 × 9 000 + 1 × 1 900 from PRODUCTS.cost_price
    assert 'type="range" data-sim="range" min="0" max="100" step="0.1"' in page
    assert "Maximum allowed discount" in page and "Set the maximum" in page
    # nothing is sent: the simulator form has no action and no field names
    sim = page[page.index("data-deal-sim"):page.index("</form>", page.index("data-deal-sim"))]
    assert "action=" not in sim and "name=" not in sim


def test_without_a_cost_price_the_manager_types_it(client):
    conn = db.connect()
    conn.execute("UPDATE products SET cost_price = NULL WHERE product_id = 2")
    conn.commit()
    conn.close()
    page = text(client.get("/orders/5001"))
    assert 'placeholder="Type it by hand"' in page
    assert "Products without a cost price in the order: 1." in page


def test_russian_texts(client):
    client.get("/?lang=ru")
    page = text(client.get("/orders/5001"))
    for words in ("Симулятор скидки", "Себестоимость, ₸", "Минимальная прибыль, ₸", "Итоговая цена",
                  "Максимальная допустимая скидка", "Даже без скидки прибыль ниже минимальной.",
                  "До минимальной прибыли не хватает {sum}."):
        assert words in page, words


def test_a_client_does_not_see_the_cost(client):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/client", data={"phone": "+77010000001", "password": "demo1234"})
    page = text(client.get("/orders/5001"))
    assert "Order 5001" in page and "data-deal-sim" not in page and "19900" not in page


def test_not_on_a_cancelled_order(client):
    conn = db.connect()
    conn.execute("UPDATE orders SET status = 'Cancelled' WHERE order_id = 5003")
    conn.commit()
    conn.close()
    assert "data-deal-sim" not in text(client.get("/orders/5003"))


def test_no_foreign_key_block_on_the_order_card(client):
    page = text(client.get("/orders/5001"))
    assert "Connected records (foreign keys)" not in page and 'class="fk-row"' not in page
    assert "Order details" in page and "Order lines" in page

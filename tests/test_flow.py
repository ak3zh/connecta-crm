"""Checks for the user flow – Assylbek: Clients list, client card, every step leads to the next one."""
import app as crm
from conftest import count


def log_in(client, login="dana@example.kz"):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/staff", data={"email": login, "password": "demo1234"})


def text(response):
    return response.get_data(as_text=True)


def test_clients_list_and_search(client):
    log_in(client)
    page = text(client.get("/clients"))
    assert "Aru Flowers" in page and "Sunny Cafe" in page and "Clients of Connecta Wholesale" in page
    page = text(client.get("/clients?q=sunny"))
    assert "Sunny Cafe" in page and "Aru Flowers" not in page
    page = text(client.get("/clients?q=701 000 00 02"))               # a phone with spaces
    assert "Nurlan Auto" in page
    assert "No client matches" in text(client.get("/clients?q=zzz"))


def test_client_card_shows_everything_and_the_next_steps(client):
    page = text(client.get("/clients/101"))
    for words in ("Aru Flowers LLP", "Dana Manager", "5001", "5004", "Call Aru Flowers about the next order",
                  "New order for Aru Flowers", "/orders/new?client_id=101", "Add a follow-up task"):
        assert words in page, words


def test_new_order_opens_with_the_client_chosen(client):
    page = text(client.get("/orders/new?client_id=103"))
    assert 'value="103" selected' in page


def test_add_client_goes_to_his_card(client):
    log_in(client)
    answer = client.post("/clients/new", data={"full_name": "Corner Shop", "phone": "+77010000077",
                                               "assigned_user_id": "2"})
    new_id = count("SELECT client_id FROM clients WHERE phone = '+77010000077'")
    assert answer.status_code == 302 and answer.location.endswith(f"/clients/{new_id}")
    assert "Corner Shop" in text(client.get(answer.location))       # the manager does not hit "Access denied"


def test_task_from_the_card_comes_back_to_the_card(client):
    log_in(client)
    answer = client.post("/tasks/new", data={"client_id": "101", "user_id": "2", "title": "Call back",
                                             "due_date": "2026-12-10", "due_hour": "10:00", "back": "client"})
    assert answer.location.endswith("/clients/101")
    assert "Call back" in text(client.get("/clients/101"))


def test_order_page_says_what_next(client):
    page = text(client.get("/orders/5001"))
    assert "What next?" in page and "/clients/101" in page and "invoice.docx" in page


def test_tasks_link_to_the_client_card(client):
    log_in(client)
    assert 'href="/clients/101"' in text(client.get("/tasks"))


def test_client_of_another_business_is_404(client):
    log_in(client, "owner@example.kz")
    client.post("/business/switch", data={"business_id": 2})
    assert client.get("/clients/101").status_code == 404
    assert "This business has no clients yet" in text(client.get("/clients"))


def test_getting_started_for_a_new_business_only(client):
    log_in(client, "owner@example.kz")
    assert "Getting started" not in text(client.get("/"))            # the wholesale shop has everything
    client.post("/business/switch", data={"business_id": 2})
    page = text(client.get("/"))
    assert "Getting started" in page and "Add the first client" in page and "Create the first order" in page


def test_clients_page_is_not_for_a_client(client):
    crm.app.config["DEMO_MODE"] = False
    client.post("/login/client", data={"phone": "+77010000001", "password": "demo1234"})
    assert client.get("/clients").status_code in (302, 403)
    assert client.get("/clients/102").status_code in (302, 403)

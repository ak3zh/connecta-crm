"""Checks for Tasks (Assylbek): new task and complete task."""
from conftest import count

NEW_TASK = {"title": "Call Green Market", "client_id": "104", "user_id": "3",
            "due_date": "2026-11-06", "due_hour": "10:00"}


def test_new_task_is_saved_as_open(client):
    page = client.post("/tasks/new", data=NEW_TASK, follow_redirects=True).get_data(as_text=True)
    assert "Task 4 created" in page and "Call Green Market" in page
    assert count("SELECT COUNT(*) FROM tasks WHERE task_id = 4 AND status = 'Open'") == 1


def test_task_without_title_or_client_is_rejected(client):
    for field in ["title", "client_id"]:
        page = client.post("/tasks/new", data=dict(NEW_TASK, **{field: ""}),
                           follow_redirects=True).get_data(as_text=True)
        assert "Task not saved" in page, field
    page = client.post("/tasks/new", data=dict(NEW_TASK, client_id="777"),      # client does not exist
                       follow_redirects=True).get_data(as_text=True)
    assert "FOREIGN KEY" in page and count("SELECT COUNT(*) FROM tasks") == 3


def test_complete_task(client):
    page = client.post("/tasks/1/done", follow_redirects=True).get_data(as_text=True)
    assert "Task 1 completed" in page and count("SELECT COUNT(*) FROM tasks WHERE task_id = 1 AND status = 'Done'") == 1
    page = client.post("/tasks/1/done", follow_redirects=True).get_data(as_text=True)   # already Done
    assert "already Done" in page
    assert client.get("/tasks").status_code == 200


def test_reopen_needs_a_manager(client):
    assert "↺ Reopen" in client.get("/tasks").get_data(as_text=True)      # a button only for Done tasks
    client.post("/tasks/2/reopen", data={"user_id": ""})                   # task 2 is Done
    assert count("SELECT COUNT(*) FROM tasks WHERE task_id = 2 AND status = 'Done'") == 1
    page = client.post("/tasks/2/reopen", data={"user_id": "2"}, follow_redirects=True).get_data(as_text=True)
    assert "Task 2 reopened" in page
    assert count("SELECT COUNT(*) FROM tasks WHERE task_id = 2 AND status = 'Open' AND user_id = 2") == 1
    page = client.post("/tasks/1/reopen", data={"user_id": "2"}, follow_redirects=True).get_data(as_text=True)
    assert "is not Done" in page                                           # task 1 is Open


NEW_CLIENT = {"full_name": "Blue Bakery", "phone": "+77010000005", "company_name": "", "assigned_user_id": "3"}


def test_new_client_is_saved(client):
    response = client.post("/clients/new", data=NEW_CLIENT)
    assert response.status_code == 302
    assert count("SELECT COUNT(*) FROM clients WHERE phone = '+77010000005' AND company_name IS NULL") == 1


def test_duplicate_warning_window(client):
    # same phone as Aru Flowers -> warning window, nothing saved yet
    page = client.post("/clients/new", data=dict(NEW_CLIENT, phone="+77010000001")).get_data(as_text=True)
    assert "Possible duplicate" in page and "Aru Flowers" in page and count("SELECT COUNT(*) FROM clients") == 4
    # "Save anyway" -> the database UNIQUE rule still rejects the phone
    page = client.post("/clients/new", data=dict(NEW_CLIENT, phone="+77010000001", confirm="yes")).get_data(as_text=True)
    assert "UNIQUE rule" in page and count("SELECT COUNT(*) FROM clients") == 4
    # same name, new phone -> warning; "Save anyway" saves it
    page = client.post("/clients/new", data=dict(NEW_CLIENT, full_name="sunny cafe")).get_data(as_text=True)
    assert "Possible duplicate" in page
    client.post("/clients/new", data=dict(NEW_CLIENT, full_name="sunny cafe", confirm="yes"))
    assert count("SELECT COUNT(*) FROM clients") == 5


def test_bad_phone_format_is_rejected(client):
    page = client.post("/clients/new", data=dict(NEW_CLIENT, phone="87010000005")).get_data(as_text=True)
    assert "CHECK rule: phone" in page and count("SELECT COUNT(*) FROM clients") == 4

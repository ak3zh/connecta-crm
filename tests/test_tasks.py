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

"""Checks for Tasks (Assylbek): new task, complete / reopen, search and filters by manager and status,
the order of tasks (a task waits for another task; the database keeps the order)."""
import pytest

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


# Sample tasks: 1 Aru Flowers / Dana / Open, 2 Sunny Cafe / Timur / Done, 3 Green Market / Timur / Overdue
def shown(client, url):
    """Task ids in the table of the page."""
    import re
    page = client.get(url).get_data(as_text=True)
    return sorted(int(n) for n in re.findall(r'<tr data-task="(\d+)"', page))


def test_filter_by_status(client):
    assert shown(client, "/tasks") == [1, 2, 3]
    assert shown(client, "/tasks?status=Open") == [1]
    assert shown(client, "/tasks?status=Done") == [2]
    assert shown(client, "/tasks?status=Overdue") == [3]


def test_filter_by_manager_and_both(client):
    assert shown(client, "/tasks?manager=3") == [2, 3]                   # Timur
    assert shown(client, "/tasks?manager=2") == [1]                      # Dana
    assert shown(client, "/tasks?manager=3&status=Done") == [2]          # Timur AND Done
    assert shown(client, "/tasks?manager=2&status=Done") == []
    assert "No tasks match this filter" in client.get("/tasks?manager=2&status=Done").get_data(as_text=True)


def test_numbers_on_the_filter_buttons(client):
    page = " ".join(client.get("/tasks?manager=3").get_data(as_text=True).split())
    assert 'Overdue <span class="count">1</span>' in page                # inside Timur: 1 overdue
    assert 'Open <span class="count">0</span>' in page                   # Timur has no Open task
    assert "Timur Manager · 2" in page and "Dana Manager · 1" in page
    assert "Showing 2 of 3 tasks" in page


def test_search_task_client_or_phone(client):
    assert shown(client, "/tasks?q=green") == [3]                        # client name
    assert shown(client, "/tasks?q=price list") == [3]                   # task text
    assert shown(client, "/tasks?q=%2B7701 000 0003") == [2]             # phone with spaces: Sunny Cafe
    assert shown(client, "/tasks?q=call&status=Open") == [1]


def test_bad_filter_values_are_ignored(client):
    assert shown(client, "/tasks?status=Lost&manager=abc&sort=x;DROP TABLE tasks") == [1, 2, 3]
    assert count("SELECT COUNT(*) FROM tasks") == 3


def test_sql_on_the_page_shows_the_filter(client):
    page = client.get("/tasks?manager=3&status=Done").get_data(as_text=True)
    assert "WHERE c.business_id = ? AND t.user_id = ? AND t.status = ?" in page and "1, 3, Done" in page


def test_filter_stays_after_an_action(client):
    answer = client.post("/tasks/1/done", data={"manager": "2", "status": "Open"})
    assert answer.location.endswith("/tasks?manager=2&status=Open")
    assert shown(client, "/tasks?manager=2&status=Open") == []             # task 1 is Done now
    answer = client.post("/tasks/new", data=dict(NEW_TASK, q="green"))
    assert answer.location.endswith("/tasks?q=green")


# ----- Order of tasks -----
# Sample: task 1 Open, task 2 Done, task 3 Overdue. New tasks get the numbers 4, 5 ...

def new_task_after(client, after, title="Next step"):
    return client.post("/tasks/new", data=dict(NEW_TASK, title=title, after_task_id=str(after)), follow_redirects=True)


def status(task_id):
    return count("SELECT status FROM tasks WHERE task_id = ?", task_id)


def test_task_waits_for_the_previous_one(client):
    page = new_task_after(client, 1).get_data(as_text=True)                 # task 4 after task 1 (Open)
    assert "Task 4 created" in page and "it waits for task 1" in page
    assert "🔒 Locked" in page and "after #1 ⏳" in page and "then #4" in page
    page = client.post("/tasks/4/done", follow_redirects=True).get_data(as_text=True)
    assert "Task 4 is locked" in page and "First complete task #1" in page and status(4) == "Open"
    client.post("/tasks/1/done")                                              # first the previous task ...
    client.post("/tasks/4/done")                                              # ... then this one works
    assert status(1) == "Done" and status(4) == "Done"


def test_the_database_itself_keeps_the_order(client):
    import sqlite3
    import db
    new_task_after(client, 3)                                                 # task 4 after task 3 (Overdue)
    conn = db.connect()
    with pytest.raises(sqlite3.IntegrityError, match="task order"):
        conn.execute("UPDATE tasks SET status = 'Done' WHERE task_id = 4")    # around the page: still rejected
    conn.close()


def test_locked_tab_and_counts(client):
    new_task_after(client, 3)
    assert shown(client, "/tasks?status=Locked") == [4]
    page = " ".join(client.get("/tasks").get_data(as_text=True).split())
    assert 'Locked <span class="count">1</span>' in page
    assert 'All <span class="count">4</span>' in page                       # a locked task is not counted twice


@pytest.mark.parametrize("task_id, before_id, text", [
    ("1", "4", "makes a circle"),                 # 4 waits for 1, so 1 cannot wait for 4
    ("1", "1", "cannot wait for itself"),
    ("4", "1", "already exists"),
    ("4", "777", "does not exist"),
    ("2", "3", "already Done, it cannot wait"),   # task 2 is Done, task 3 is not
])
def test_bad_links_are_rejected(client, task_id, before_id, text):
    new_task_after(client, 1)
    page = client.post("/tasks/link", data={"task_id": task_id, "depends_on_task_id": before_id},
                       follow_redirects=True).get_data(as_text=True)
    assert "Not linked" in page and text in page
    assert count("SELECT COUNT(*) FROM task_dependencies") == 1


def test_longer_circle_is_rejected(client):
    new_task_after(client, 1)                                                 # 4 after 1
    new_task_after(client, 4)                                                 # 5 after 4
    page = client.post("/tasks/link", data={"task_id": "1", "depends_on_task_id": "5"},
                       follow_redirects=True).get_data(as_text=True)          # 1 after 5: 1 -> 5 -> 4 -> 1
    assert "makes a circle" in page and count("SELECT COUNT(*) FROM task_dependencies") == 2


def test_link_and_unlink_existing_tasks(client):
    page = client.post("/tasks/link", data={"task_id": "1", "depends_on_task_id": "3"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Linked: task 1 can be done only after task 3" in page and shown(client, "/tasks?status=Locked") == [1]
    client.post("/tasks/1/unlink/3")
    assert count("SELECT COUNT(*) FROM task_dependencies") == 0 and shown(client, "/tasks?status=Locked") == []


def test_reopen_keeps_the_order(client):
    new_task_after(client, 2)                                                 # 4 after 2 (2 is Done)
    client.post("/tasks/4/done")
    page = client.post("/tasks/2/reopen", data={"user_id": "2"}, follow_redirects=True).get_data(as_text=True)
    assert "not reopened" in page and "reopen that one first" in page and status(2) == "Done"
    client.post("/tasks/4/reopen", data={"user_id": "2"})                    # the later task first ...
    client.post("/tasks/2/reopen", data={"user_id": "2"})                    # ... then the earlier one
    assert status(4) == "Open" and status(2) == "Open"


def test_task_and_link_are_saved_together(client):
    page = new_task_after(client, 777).get_data(as_text=True)                 # the task it waits for does not exist
    assert "Task not saved" in page
    assert count("SELECT COUNT(*) FROM tasks") == 3                           # ROLLBACK: no task without its link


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

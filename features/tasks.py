"""Tasks – Assylbek (Application & Development, Frontend).

New task: the manager adds a follow-up task for a client (status Open).
Complete task: one click sets the status to Done.
"""
import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, url_for

import db

bp = Blueprint("tasks", __name__)
NAV = [("tasks.tasks_page", "Tasks")]

TASKS_SQL = """SELECT t.task_id, t.title, t.due_time, t.status, c.full_name AS client, c.phone,
       u.full_name AS manager
FROM tasks t
JOIN clients c ON t.client_id = c.client_id
JOIN users u   ON t.user_id = u.user_id
ORDER BY t.status = 'Done', t.due_time;"""


@bp.route("/tasks")
def tasks_page():
    conn = db.connect()
    tasks = conn.execute(TASKS_SQL).fetchall()
    clients = conn.execute("SELECT client_id, full_name FROM clients ORDER BY client_id").fetchall()
    managers = conn.execute("SELECT user_id, full_name FROM users WHERE role = 'Manager'").fetchall()
    conn.close()
    return render_template("tasks.html", tasks=tasks, clients=clients, managers=managers, tasks_sql=TASKS_SQL)


@bp.route("/tasks/new", methods=["POST"])
def new_task():
    f = request.form
    # "2026-11-05" + "10:00" -> "2026-11-05 10:00"; no date -> NULL (the NOT NULL rule rejects it)
    due_time = f"{f['due_date']} {f.get('due_hour', '')}".strip() if f.get("due_date") else None
    conn = db.connect()
    task_id = conn.execute("SELECT COALESCE(MAX(task_id), 0) + 1 FROM tasks").fetchone()[0]
    try:
        # Empty fields become NULL, so the NOT NULL and FOREIGN KEY rules in the database check them
        conn.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, 'Open')",
                     (task_id, f.get("client_id") or None, f.get("user_id") or None,
                      f.get("title", "").strip() or None, due_time))
        flash(f"Task {task_id} created: 1 row in TASKS with status Open.", "ok")
    except sqlite3.IntegrityError as e:
        flash(f"Task not saved: {e} (a required field is empty or the client/manager does not exist).", "error")
    finally:
        conn.close()
    return redirect(url_for("tasks.tasks_page"))


@bp.route("/tasks/<int:task_id>/done", methods=["POST"])
def complete_task(task_id):
    conn = db.connect()
    changed = conn.execute("UPDATE tasks SET status = 'Done' WHERE task_id = ? AND status <> 'Done'",
                           (task_id,)).rowcount
    conn.close()
    if changed:
        flash(f"Task {task_id} completed (UPDATE tasks SET status = 'Done').", "ok")
    else:
        flash(f"Task {task_id} does not exist or is already Done.", "error")
    return redirect(url_for("tasks.tasks_page"))

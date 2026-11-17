"""Tasks and clients – Assylbek (Application & Development, Frontend).

New task: the manager adds a follow-up task for a client (status Open).
Complete task: one click sets the status to Done.
Reopen task: if Done was clicked by mistake, the task can be opened again, but only after
  a confirm window, and you must choose WHO will follow it up and confirm it.
New client: before saving we look for the same phone or the same name and show a WARNING window.
  "Save anyway" sends the row to the database: a duplicate phone is still rejected by UNIQUE.
"""
import sqlite3
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for

import db

bp = Blueprint("tasks", __name__)
NAV = [("tasks.tasks_page", "Tasks"), ("tasks.new_client", "Add client")]

TASKS_SQL = """SELECT t.task_id, t.title, t.due_time, t.status, c.full_name AS client, c.phone,
       u.full_name AS manager
FROM tasks t
JOIN clients c ON t.client_id = c.client_id
JOIN users u   ON t.user_id = u.user_id
ORDER BY t.status = 'Done', t.due_time;"""

DUPLICATES_SQL = """SELECT c.client_id, c.full_name, c.phone, u.full_name AS manager
FROM clients c JOIN users u ON c.assigned_user_id = u.user_id
WHERE c.phone = ? OR lower(c.full_name) = lower(?);"""


def managers(conn):
    return conn.execute("SELECT user_id, full_name FROM users WHERE role = 'Manager'").fetchall()


@bp.route("/tasks")
def tasks_page():
    conn = db.connect()
    tasks = conn.execute(TASKS_SQL).fetchall()
    clients = conn.execute("SELECT client_id, full_name FROM clients WHERE deleted_at IS NULL "
                           "ORDER BY client_id").fetchall()       # deleted clients are not offered
    staff = managers(conn)
    conn.close()
    return render_template("tasks.html", tasks=tasks, clients=clients, managers=staff, tasks_sql=TASKS_SQL)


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


@bp.route("/tasks/<int:task_id>/reopen", methods=["POST"])
def reopen_task(task_id):
    user_id = request.form.get("user_id") or None      # who will follow up and confirm
    if user_id is None:
        flash("Choose who will follow up this task. Nothing was changed.", "error")
        return redirect(url_for("tasks.tasks_page"))
    conn = db.connect()
    try:
        # The FOREIGN KEY rule checks that this manager exists
        changed = conn.execute("UPDATE tasks SET status = 'Open', user_id = ? WHERE task_id = ? AND status = 'Done'",
                               (user_id, task_id)).rowcount
        if changed:
            flash(f"Task {task_id} reopened: status Open again, manager {user_id} must follow it up.", "ok")
        else:
            flash(f"Task {task_id} does not exist or is not Done.", "error")
    except sqlite3.IntegrityError as e:
        flash(f"Not reopened: {e}. Nothing was changed.", "error")
    finally:
        conn.close()
    return redirect(url_for("tasks.tasks_page"))


@bp.route("/clients/new", methods=["GET", "POST"])
def new_client():
    form = request.form.to_dict() if request.method == "POST" else {}
    duplicates, error = [], None
    conn = db.connect()
    if request.method == "POST":
        phone, name = form.get("phone", "").strip(), form.get("full_name", "").strip()
        duplicates = conn.execute(DUPLICATES_SQL, (phone, name)).fetchall()
        if not duplicates or form.get("confirm") == "yes":
            client_id = conn.execute("SELECT COALESCE(MAX(client_id), 0) + 1 FROM clients").fetchone()[0]
            try:
                conn.execute("INSERT INTO clients (client_id, full_name, phone, company_name, assigned_user_id, created_at) "
                             "VALUES (?, ?, ?, ?, ?, ?)",
                             (client_id, name or None, phone or None, form.get("company_name", "").strip() or None,
                              form.get("assigned_user_id") or None, date.today().isoformat()))
                conn.close()
                flash(f"Client {client_id} '{name}' saved: 1 row in CLIENTS.", "ok")
                return redirect(url_for("tables") + "#clients")
            except sqlite3.IntegrityError as e:
                duplicates = []                          # the database has the last word: show its rule
                if "UNIQUE" in str(e):
                    error = "UNIQUE rule: a client with this phone already exists."
                elif "phone GLOB" in str(e):
                    error = "CHECK rule: phone must look like +7XXXXXXXXXX."
                else:
                    error = "NOT NULL rule: name, phone and manager are required."
                error += f" SQLite error: {e}. Nothing was saved."
    staff = managers(conn)
    conn.close()
    return render_template("new_client.html", form=form, managers=staff, duplicates=duplicates,
                           error=error, duplicates_sql=DUPLICATES_SQL)

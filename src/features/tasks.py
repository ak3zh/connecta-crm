"""Tasks and clients – Assylbek (Application & Development, Frontend).

Task list: search (task, client or phone) and filters by MANAGER and by STATUS (Open / Overdue / Done / Locked),
  with the number of tasks on every filter button, and sorting. The filter stays after every action.
Order of tasks: a task can wait for other tasks ("do #4 only after #3"). While #3 is not Done, #4 is LOCKED:
  it cannot be completed. The DATABASE keeps this order (TRIGGERS on TASK_DEPENDENCIES in connecta_crm.sql),
  so even a request sent around the page is rejected. No circles (#3 after #4 after #3), and a Done task
  cannot be reopened while a later task is already Done.
New task: the manager adds a follow-up task for a client (status Open).
Complete task: one click sets the status to Done.
Reopen task: if Done was clicked by mistake, the task can be opened again, but only after
  a confirm window, and you must choose WHO will follow it up and confirm it.
New client: before saving we look for the same phone or the same name and show a WARNING window.
  "Save anyway" sends the row to the database: a duplicate phone is still rejected by UNIQUE.
Several businesses (Database 2.9, Almas): the list, the counts, the managers and the clients are only those of
  the business chosen at the top (db.business_id()). A task of another business cannot be changed from here.
"""
import sqlite3
from datetime import date

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

import db
from features.i18n import translate as tr
import kz

bp = Blueprint("tasks", __name__)
NAV = [("tasks.tasks_page", "Tasks"), ("tasks.new_client", "Add client")]

TASKS_SQL = """SELECT t.task_id, t.title, t.due_time, t.status, t.client_id, c.full_name AS client, c.phone,
       u.full_name AS manager,
       (SELECT COUNT(*) FROM task_dependencies d JOIN tasks p ON p.task_id = d.depends_on_task_id
        WHERE d.task_id = t.task_id AND p.status <> 'Done') AS waits_open
FROM tasks t
JOIN clients c ON t.client_id = c.client_id
JOIN users u   ON t.user_id = u.user_id"""

STATUSES = ["Open", "Overdue", "Done"]           # the same values as CHECK (status IN (...)) in the database
LOCKED = "Locked"                                # not a status in the table: a task that waits for an unfinished task
LOCKED_SQL = ("EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks p ON p.task_id = d.depends_on_task_id "
              "WHERE d.task_id = t.task_id AND p.status <> 'Done')")
# Every link: which task waits for which, with the title and status of the task it waits for
DEPENDENCIES_SQL = """SELECT d.task_id, d.depends_on_task_id AS before_id, p.title, p.status
FROM task_dependencies d JOIN tasks p ON p.task_id = d.depends_on_task_id
JOIN clients c ON c.client_id = p.client_id
WHERE c.business_id = ?
ORDER BY d.task_id, d.depends_on_task_id"""
# A task of the chosen business (the business of its client): used in every UPDATE, so another business is safe
IN_BUSINESS = "client_id IN (SELECT client_id FROM clients WHERE business_id = ?)"
# Database message -> clear sentence (the rules are TRIGGERS and keys of TASK_DEPENDENCIES)
ORDER_RULES = [("waits for is not done", "it waits for a task that is not Done yet"),
               ("later task is already done", "a task that waits for it is already Done – reopen that one first"),
               ("makes a circle", "this link makes a circle – the tasks would wait for each other forever"),
               ("already done, it cannot wait", "this task is already Done, it cannot wait for an open task"),
               ("UNIQUE", "this link already exists"), ("CHECK", "a task cannot wait for itself"),
               ("FOREIGN KEY", "this task does not exist")]


def order_rule(error):
    """sqlite3.IntegrityError -> "Task order rule: ..." (which rule of the database said no)."""
    text = next((sentence for key, sentence in ORDER_RULES if key in str(error)), str(error))
    return tr("Task order rule: {rule}. Nothing was changed.", rule=tr(text))
# Sorting: only these keys are accepted, so no text from the URL goes into the SQL itself
SORTS = {"due": ("Due: soonest first", "t.status = 'Done', t.due_time"),
         "late": ("Due: latest first", "t.due_time DESC"),
         "client": ("Client A–Z", "c.full_name, t.due_time"),
         "manager": ("Manager A–Z", "u.full_name, t.due_time")}

DUPLICATES_SQL = """SELECT c.client_id, c.full_name, c.phone, u.full_name AS manager
FROM clients c JOIN users u ON c.assigned_user_id = u.user_id
WHERE c.phone = ? OR (lower(c.full_name) = lower(?) AND c.business_id = ?);"""


def managers(conn):
    """The managers of the chosen business (BUSINESS_MEMBERS, Database 2.9)."""
    return conn.execute("SELECT u.user_id, u.full_name FROM users u JOIN business_members m ON m.user_id = u.user_id "
                        "WHERE m.business_id = ? AND m.role = 'Manager' ORDER BY u.user_id",
                        (db.business_id(),)).fetchall()


def view_args():
    """Search, manager, status and sort from the link (?q=...&manager=3&status=Open). Unknown values are ignored."""
    args = {"q": request.values.get("q", "").strip(),
            "manager": request.values.get("manager", ""),
            "status": request.values.get("status", ""),
            "sort": request.values.get("sort", "due")}
    if not args["manager"].isdigit():
        args["manager"] = ""
    if args["status"] not in STATUSES + [LOCKED]:
        args["status"] = ""
    if args["sort"] not in SORTS:
        args["sort"] = "due"
    return args


def keep():
    """The same as view_args() without empty / default values: for short links after an action."""
    return {key: value for key, value in view_args().items() if value not in ("", "due")}


def where(args, skip=None):
    """WHERE part + its ? values. skip='status' / 'manager' leaves one filter out: used to count the buttons."""
    parts, params = ["c.business_id = ?"], [db.business_id()]     # only the chosen business (2.9)
    if args["q"]:
        # Part of the task, the client name or the phone (spaces in a typed phone are ignored)
        parts.append("(t.title LIKE '%' || ? || '%' OR c.full_name LIKE '%' || ? || '%' "
                     "OR c.phone LIKE '%' || ? || '%')")
        params += [args["q"], args["q"], args["q"].replace(" ", "")]
    if args["manager"] and skip != "manager":
        parts.append("t.user_id = ?")
        params.append(int(args["manager"]))
    if args["status"] == LOCKED and skip != "status":
        parts.append(LOCKED_SQL)
    elif args["status"] and skip != "status":
        parts.append("t.status = ?")
        params.append(args["status"])
    return ("WHERE " + " AND ".join(parts) if parts else ""), params


@bp.route("/tasks")
def tasks_page():
    args = view_args()
    conn = db.connect()
    sql_where, params = where(args)
    sql = f"{TASKS_SQL}\n{sql_where}\nORDER BY {SORTS[args['sort']][1]};".replace("\n\n", "\n")
    tasks = conn.execute(sql, params).fetchall()

    # Numbers on the buttons: status buttons count inside the chosen manager, manager buttons inside the chosen status
    base = "FROM tasks t JOIN clients c ON t.client_id = c.client_id JOIN users u ON t.user_id = u.user_id"
    w, p = where(args, skip="status")
    by_status = dict(conn.execute(f"SELECT t.status, COUNT(*) {base} {w} GROUP BY t.status", p).fetchall())
    all_count = sum(by_status.values())             # "All" = Open + Overdue + Done (Locked tasks are inside them)
    by_status[LOCKED] = conn.execute(f"SELECT COUNT(*) {base} {w} {'AND' if w else 'WHERE'} {LOCKED_SQL}", p).fetchone()[0]
    w, p = where(args, skip="manager")
    by_manager = dict(conn.execute(f"SELECT t.user_id, COUNT(*) {base} {w} GROUP BY t.user_id", p).fetchall())
    # Every manager, plus anyone else who has tasks (e.g. the Admin)
    biz = db.business_id()
    people = conn.execute("SELECT u.user_id, u.full_name FROM users u WHERE u.user_id IN "
                          "(SELECT user_id FROM business_members WHERE business_id = ? AND role = 'Manager') "
                          "OR u.user_id IN (SELECT t.user_id FROM tasks t WHERE t." + IN_BUSINESS + ") "
                          "ORDER BY u.full_name", (biz, biz)).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM tasks WHERE " + IN_BUSINESS, (biz,)).fetchone()[0]
    waits_for, next_tasks = {}, {}
    for link in conn.execute(DEPENDENCIES_SQL, (biz,)).fetchall():
        waits_for.setdefault(link["task_id"], []).append(link)
        next_tasks.setdefault(link["before_id"], []).append(link["task_id"])
    every_task = conn.execute("SELECT task_id, title, status FROM tasks WHERE " + IN_BUSINESS + " ORDER BY task_id",
                              (biz,)).fetchall()
    clients = conn.execute("SELECT client_id, full_name FROM clients WHERE deleted_at IS NULL AND business_id = ? "
                           "ORDER BY client_id", (biz,)).fetchall()       # deleted clients are not offered
    staff = managers(conn)
    conn.close()
    login = session.get("login") or {}
    me = login.get("id") if login.get("kind") == "user" else None
    return render_template("tasks.html", tasks=tasks, clients=clients, managers=staff, people=people,
                           args=args, statuses=STATUSES + [LOCKED], sorts=SORTS, by_status=by_status, by_manager=by_manager,
                           waits_for=waits_for, next_tasks=next_tasks, every_task=every_task, all_count=all_count,
                           total=total, me=me, tasks_sql=sql, sql_params=params)


@bp.route("/tasks/new", methods=["POST"])
def new_task():
    f = request.form
    # "2026-11-05" + "10:00" -> "2026-11-05 10:00"; no date -> NULL (the NOT NULL rule rejects it)
    due_time = f"{f['due_date']} {f.get('due_hour', '')}".strip() if f.get("due_date") else None
    after = f.get("after_task_id") or None            # optional: this task waits for another task
    conn = db.connect()
    other = conn.execute("SELECT business_id FROM clients WHERE client_id = ?", (f.get("client_id") or None,)).fetchone()
    if other is not None and other[0] != db.business_id():
        conn.close()
        flash(tr("Task not saved: this client belongs to another business. Switch to that business first."), "error")
        return redirect(url_for("tasks.tasks_page", **keep()))
    task_id = conn.execute("SELECT COALESCE(MAX(task_id), 0) + 1 FROM tasks").fetchone()[0]
    conn.execute("BEGIN")                             # the task and its link are saved together or not at all
    try:
        # Empty fields become NULL, so the NOT NULL and FOREIGN KEY rules in the database check them
        conn.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, 'Open')",
                     (task_id, f.get("client_id") or None, f.get("user_id") or None,
                      f.get("title", "").strip() or None, due_time))
        if after:
            conn.execute("INSERT INTO task_dependencies VALUES (?, ?)", (task_id, after))
        conn.execute("COMMIT")
        flash(tr("Task {id} created: 1 row in TASKS with status Open", id=task_id)
              + (" + " + tr("1 row in TASK_DEPENDENCIES: it waits for task {after}.", after=after) if after else "."), "ok")
    except sqlite3.IntegrityError as e:
        conn.execute("ROLLBACK")
        flash(tr("Task not saved: {e} (a required field is empty or the client/manager/task does not exist).", e=e), "error")
    finally:
        conn.close()
    # User flow: a task added on the client card goes back to the card (features/flow.py)
    if f.get("back") == "client" and f.get("client_id", "").isdigit() and "flow.client_card" in current_app.view_functions:
        return redirect(url_for("flow.client_card", client_id=int(f["client_id"])))
    return redirect(url_for("tasks.tasks_page", **keep()))


@bp.route("/tasks/<int:task_id>/done", methods=["POST"])
def complete_task(task_id):
    conn = db.connect()
    try:
        changed = conn.execute("UPDATE tasks SET status = 'Done' WHERE task_id = ? AND status <> 'Done' AND "
                               + IN_BUSINESS, (task_id, db.business_id())).rowcount
    except sqlite3.IntegrityError as e:
        # The TRIGGER task_waits_for_previous said no: name the tasks it still waits for
        before = conn.execute("SELECT p.task_id FROM task_dependencies d JOIN tasks p ON p.task_id = d.depends_on_task_id "
                              "WHERE d.task_id = ? AND p.status <> 'Done'", (task_id,)).fetchall()
        conn.close()
        flash(tr("Task {id} is locked.", id=task_id) + f" {order_rule(e)} " + tr("First complete task")
              + " " + ", ".join(f"#{row[0]}" for row in before) + ".", "error")
        return redirect(url_for("tasks.tasks_page", **keep()))
    conn.close()
    if changed:
        flash(tr("Task {id} completed", id=task_id) + " (UPDATE tasks SET status = 'Done').", "ok")
    else:
        flash(tr("Task {id} does not exist or is already Done.", id=task_id), "error")
    return redirect(url_for("tasks.tasks_page", **keep()))


@bp.route("/tasks/<int:task_id>/reopen", methods=["POST"])
def reopen_task(task_id):
    user_id = request.form.get("user_id") or None      # who will follow up and confirm
    if user_id is None:
        flash(tr("Choose who will follow up this task. Nothing was changed."), "error")
        return redirect(url_for("tasks.tasks_page", **keep()))
    conn = db.connect()
    try:
        # The FOREIGN KEY rule checks that this manager exists
        changed = conn.execute("UPDATE tasks SET status = 'Open', user_id = ? WHERE task_id = ? AND status = 'Done' "
                               "AND " + IN_BUSINESS, (user_id, task_id, db.business_id())).rowcount
        if changed:
            flash(tr("Task {id} reopened: status Open again, manager {user} must follow it up.", id=task_id, user=user_id), "ok")
        else:
            flash(tr("Task {id} does not exist or is not Done.", id=task_id), "error")
    except sqlite3.IntegrityError as e:
        flash(tr("Task {id} not reopened.", id=task_id) + " " + (order_rule(e) if "task order" in str(e) else f"{e}. " + tr("Nothing was changed.")),
              "error")
    finally:
        conn.close()
    return redirect(url_for("tasks.tasks_page", **keep()))


@bp.route("/tasks/link", methods=["POST"])
def link_tasks():
    """Task A can be done only after task B: one row in TASK_DEPENDENCIES. The database checks every rule."""
    task_id, before_id = request.form.get("task_id") or None, request.form.get("depends_on_task_id") or None
    if task_id is None or before_id is None:
        flash(tr("Choose both tasks. Nothing was changed."), "error")
        return redirect(url_for("tasks.tasks_page", **keep()))
    conn = db.connect()
    mine = conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id IN (?, ?) AND " + IN_BUSINESS,
                        (task_id, before_id, db.business_id())).fetchone()[0]
    if mine < 2 and task_id != before_id:
        exist = conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id IN (?, ?)", (task_id, before_id)).fetchone()[0]
        if exist == 2:                                # both exist, but one is a task of another business
            conn.close()
            flash(tr("Not linked: both tasks must belong to the chosen business. Nothing was changed."), "error")
            return redirect(url_for("tasks.tasks_page", **keep()))
    try:
        conn.execute("INSERT INTO task_dependencies VALUES (?, ?)", (task_id, before_id))
        flash(tr("Linked: task {id} can be done only after task {before}", id=task_id, before=before_id)
              + f" (INSERT INTO task_dependencies VALUES ({task_id}, {before_id})).", "ok")
    except sqlite3.IntegrityError as e:
        flash(tr("Not linked.") + f" {order_rule(e)} SQLite error: {e}.", "error")
    finally:
        conn.close()
    return redirect(url_for("tasks.tasks_page", **keep()))


@bp.route("/tasks/<int:task_id>/unlink/<int:before_id>", methods=["POST"])
def unlink_tasks(task_id, before_id):
    conn = db.connect()
    removed = conn.execute("DELETE FROM task_dependencies WHERE task_id = ? AND depends_on_task_id = ? "
                           "AND task_id IN (SELECT task_id FROM tasks WHERE " + IN_BUSINESS + ")",
                           (task_id, before_id, db.business_id())).rowcount
    conn.close()
    if removed:
        flash(tr("Link removed: task {id} no longer waits for task {before}.", id=task_id, before=before_id), "ok")
    else:
        flash(tr("This link does not exist. Nothing was changed."), "error")
    return redirect(url_for("tasks.tasks_page", **keep()))


@bp.route("/clients/new", methods=["GET", "POST"])
def new_client():
    form = request.form.to_dict() if request.method == "POST" else {}
    duplicates, error = [], None
    conn = db.connect()
    if request.method == "POST":
        phone, name = form.get("phone", "").strip(), form.get("full_name", "").strip()
        bin_ = form.get("bin", "").strip() or None
        duplicates = conn.execute(DUPLICATES_SQL, (phone, name, db.business_id())).fetchall()
        if bin_ and not kz.bin_is_valid(bin_):           # a clear message first; the CHECK of the database is the last word
            duplicates, error = [], ("BIN / IIN is not valid: it must be 12 digits and the last digit is a check digit "
                                     "(like 180340012346). Nothing was saved.")
        elif not duplicates or form.get("confirm") == "yes":
            client_id = conn.execute("SELECT COALESCE(MAX(client_id), 0) + 1 FROM clients").fetchone()[0]
            try:
                conn.execute("INSERT INTO clients (client_id, full_name, phone, company_name, assigned_user_id, created_at, "
                             "business_id, bin) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (client_id, name or None, phone or None, form.get("company_name", "").strip() or None,
                              form.get("assigned_user_id") or None, date.today().isoformat(), db.business_id(), bin_))
                conn.close()
                flash(tr("Client {id} '{name}' saved: 1 row in CLIENTS. What next? Create the first order "
                         "or a follow-up task right on this page.", id=client_id, name=name), "ok")
                # User flow (Assylbek): straight to the card of the new client, with the next steps on it
                if "flow.client_card" in current_app.view_functions:
                    return redirect(url_for("flow.client_card", client_id=client_id))
                return redirect(url_for("home"))
            except sqlite3.IntegrityError as e:
                duplicates = []                          # the database has the last word: show its rule
                if "UNIQUE" in str(e):
                    error = "UNIQUE rule: a client with this phone already exists."
                elif "phone GLOB" in str(e):
                    error = "CHECK rule: phone must look like +7XXXXXXXXXX."
                elif "clients_bin_check" in str(e):
                    error = "CHECK rule: BIN / IIN must be 12 digits with a correct check digit."
                elif "does not work in the business" in str(e):
                    error = "Business rule (TRIGGER): this manager does not work in the chosen business."
                else:
                    error = "NOT NULL rule: name, phone and manager are required."
                error += f" SQLite error: {e}. Nothing was saved."
    staff = managers(conn)
    conn.close()
    return render_template("new_client.html", form=form, managers=staff, duplicates=duplicates,
                           error=error, duplicates_sql=DUPLICATES_SQL)

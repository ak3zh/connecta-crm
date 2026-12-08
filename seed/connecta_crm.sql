-- Connecta CRM - database for Task 9 (CRM for Small Business)
-- Main action: a sales manager creates a new order for a client.
-- All data below is fictional.
-- Version 2 (week of 2026-11-12): passwords are stored only as a hash (password_hash),
-- a Warehouse role, clear format rules for email and phone, ON DELETE RESTRICT
-- (a client with orders or tasks cannot be deleted) and the AUDIT_LOG table.
-- Version 2.1: ORDER_STATUS_HISTORY (who changed the status of an order, when, from what to what).
-- Version 2.2: soft delete of clients (deleted_at + triggers) and a more detailed AUDIT_LOG
--              (category, http_status, detail and more result values).
-- Version 2.3: every product has a unique EAN-13 barcode (warehouse scan and search).
-- Version 2.4: TASK_DEPENDENCIES – the order of tasks: a task can be done only after the tasks it waits for.
-- Version 2.5: PASSWORD_RESETS – reset a forgotten password with a one-time link sent by e-mail.
-- Version 2.6: ACCOUNT_ARCHIVE – the Admin archives and restores clients and employees (Almas).
-- Version 2.7: VIEWS for the sales report and INDEXES on the foreign keys (Akezhan).
-- Version 2.8: e-mail confirmation (Dias): CLIENTS.email, email_confirmed_at, ACCOUNT_TOKENS.
--              The same database for PostgreSQL: connecta_crm_pg.sql.
-- Version 2.9: several businesses in one CRM (Almas). One person (one e-mail or phone) can work in
--              several businesses with a different role in each, and switches between them.
--              BUSINESSES + BUSINESS_MEMBERS; CLIENTS and PRODUCTS belong to one business
--              (orders and tasks belong to the business of their client); USERS.phone for the login;
--              TRIGGERS keep every order, order line and task inside ONE business.
-- Version 3.0 (Akezhan): PAYMENTS (client debts, payments in parts); SUPPLIERS, PRODUCTS.cost_price and
--              supplier_id (profit, "What to buy"), BUSINESSES.vat_payer (VAT 16% in the invoice).
-- Demo password for every sample account: demo1234 (fictional demo data only; stored only as a scrypt hash;
--   on the working site on the internet these passwords were changed)

-- Businesses (Almas): e.g. a wholesale shop and a print house of the same owner.
CREATE TABLE businesses (
    business_id  INTEGER PRIMARY KEY,
    name         VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    created_at   TIMESTAMP    NOT NULL
);

CREATE TABLE users (
    user_id      INTEGER PRIMARY KEY,
    full_name    VARCHAR(100) NOT NULL,
    email        VARCHAR(100) NOT NULL UNIQUE CHECK (email LIKE '_%@_%._%'),
    role         VARCHAR(20)  NOT NULL CHECK (role IN ('Admin', 'Manager', 'Warehouse', 'User')),
                                                -- the main role; Admin here = owner of the whole system
    password_hash VARCHAR(200) NOT NULL,        -- never the password itself
    email_confirmed_at TIMESTAMP,               -- NULL = the e-mail is not confirmed yet
    phone        VARCHAR(12)  UNIQUE            -- NULL allowed: log in with the e-mail OR this phone (2.9)
                 CHECK (phone GLOB '+7[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]')
);

-- Who works in which business and with which role (Almas). One user – many businesses (M:N).
-- The role on the pages is the role in the CHOSEN business: Admin in one, Manager in another.
CREATE TABLE business_members (
    business_id  INTEGER     NOT NULL,
    user_id      INTEGER     NOT NULL,
    role         VARCHAR(20) NOT NULL CHECK (role IN ('Admin', 'Manager', 'Warehouse')),
    PRIMARY KEY (business_id, user_id),          -- a person is in a business only once
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)     REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE clients (
    client_id         INTEGER PRIMARY KEY,
    full_name         VARCHAR(100) NOT NULL,
    phone             VARCHAR(12)  NOT NULL UNIQUE
                      CHECK (phone GLOB '+7[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
    company_name      VARCHAR(100),               -- NULL allowed: a private person has no company
    assigned_user_id  INTEGER      NOT NULL,
    created_at        DATE         NOT NULL,
    password_hash     VARCHAR(200),               -- NULL = the client has no online account yet
    deleted_at        TIMESTAMP,                  -- soft delete: NULL = active; a date = deleted (can be restored)
    email             VARCHAR(100) UNIQUE CHECK (email LIKE '_%@_%._%'),   -- NULL = no e-mail (log in by phone)
    email_confirmed_at TIMESTAMP,                 -- NULL = not confirmed: a client who signed up online cannot log in yet
    business_id       INTEGER      NOT NULL DEFAULT 1,   -- the business this client buys from (2.9)
    -- BIN of a company / IIN of a person: 12 digits, the last one is a check digit (weights 1..11, mod 11); NULL = not given
    bin               VARCHAR(12)  CONSTRAINT clients_bin_check CHECK (bin IS NULL OR CASE WHEN length(bin) = 12 AND bin NOT GLOB '*[^0-9]*' THEN
                        CASE (1*CAST(substr(bin, 1, 1) AS INTEGER) + 2*CAST(substr(bin, 2, 1) AS INTEGER) + 3*CAST(substr(bin, 3, 1) AS INTEGER) + 4*CAST(substr(bin, 4, 1) AS INTEGER) + 5*CAST(substr(bin, 5, 1) AS INTEGER) + 6*CAST(substr(bin, 6, 1) AS INTEGER) + 7*CAST(substr(bin, 7, 1) AS INTEGER) + 8*CAST(substr(bin, 8, 1) AS INTEGER) + 9*CAST(substr(bin, 9, 1) AS INTEGER) + 10*CAST(substr(bin, 10, 1) AS INTEGER) + 11*CAST(substr(bin, 11, 1) AS INTEGER)) % 11
                        WHEN 10 THEN (3*CAST(substr(bin, 1, 1) AS INTEGER) + 4*CAST(substr(bin, 2, 1) AS INTEGER) + 5*CAST(substr(bin, 3, 1) AS INTEGER) + 6*CAST(substr(bin, 4, 1) AS INTEGER) + 7*CAST(substr(bin, 5, 1) AS INTEGER) + 8*CAST(substr(bin, 6, 1) AS INTEGER) + 9*CAST(substr(bin, 7, 1) AS INTEGER) + 10*CAST(substr(bin, 8, 1) AS INTEGER) + 11*CAST(substr(bin, 9, 1) AS INTEGER) + 1*CAST(substr(bin, 10, 1) AS INTEGER) + 2*CAST(substr(bin, 11, 1) AS INTEGER)) % 11 = CAST(substr(bin, 12, 1) AS INTEGER)
                        WHEN CAST(substr(bin, 12, 1) AS INTEGER) THEN TRUE ELSE FALSE END
                        ELSE FALSE END),
    FOREIGN KEY (assigned_user_id) REFERENCES users(user_id) ON DELETE RESTRICT,
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT
);

CREATE TABLE products (
    product_id      INTEGER PRIMARY KEY,
    product_name    VARCHAR(100)  NOT NULL,
    price           DECIMAL(10,2) NOT NULL CHECK (price > 0),
    stock_quantity  INTEGER       NOT NULL CHECK (stock_quantity >= 0),
    -- EAN-13 barcode: every product has one, no two products share it, exactly 13 digits.
    -- 487... = Kazakhstan (supplier codes); 200... = our own shop codes for new products.
    barcode         VARCHAR(13)   NOT NULL UNIQUE
                    CHECK (length(barcode) = 13 AND barcode NOT GLOB '*[^0-9]*'),
    business_id     INTEGER       NOT NULL DEFAULT 1,   -- the business that sells it (2.9)
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT
);

CREATE TABLE orders (
    order_id       INTEGER PRIMARY KEY,
    client_id      INTEGER       NOT NULL,
    user_id        INTEGER       NOT NULL,
    order_date     DATE          NOT NULL,
    delivery_date  DATE          NOT NULL,
    status         VARCHAR(20)   NOT NULL CHECK (status IN ('New', 'Paid', 'Delivered', 'Cancelled')),
    total_amount   DECIMAL(10,2) NOT NULL CHECK (total_amount > 0),
    CHECK (delivery_date >= order_date),
    FOREIGN KEY (client_id) REFERENCES clients(client_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)   REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE order_items (
    order_item_id  INTEGER PRIMARY KEY,
    order_id       INTEGER       NOT NULL,
    product_id     INTEGER       NOT NULL,
    quantity       INTEGER       NOT NULL CHECK (quantity > 0),
    unit_price     DECIMAL(10,2) NOT NULL CHECK (unit_price > 0),
    FOREIGN KEY (order_id)   REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT
);

CREATE TABLE tasks (
    task_id    INTEGER PRIMARY KEY,
    client_id  INTEGER      NOT NULL,
    user_id    INTEGER      NOT NULL,
    title      VARCHAR(150) NOT NULL,
    due_time   TIMESTAMP    NOT NULL,
    status     VARCHAR(20)  NOT NULL CHECK (status IN ('Open', 'Done', 'Overdue')),
    FOREIGN KEY (client_id) REFERENCES clients(client_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)   REFERENCES users(user_id) ON DELETE RESTRICT
);

-- Order of tasks (Assylbek): "task_id can be done only after depends_on_task_id is Done".
-- A separate table (not a column in TASKS): a task may wait for several tasks (M:N of TASKS with itself),
-- and a task without an order needs no row here (no NULLs).
CREATE TABLE task_dependencies (
    task_id             INTEGER NOT NULL,        -- this task ...
    depends_on_task_id  INTEGER NOT NULL,        -- ... waits for this task
    PRIMARY KEY (task_id, depends_on_task_id),   -- the same link only once
    CHECK (task_id <> depends_on_task_id),       -- a task cannot wait for itself
    FOREIGN KEY (task_id)            REFERENCES tasks(task_id) ON DELETE RESTRICT,
    FOREIGN KEY (depends_on_task_id) REFERENCES tasks(task_id) ON DELETE RESTRICT
);

-- Password reset (Danil): "Forgot password?" sends a one-time secret link by e-mail.
-- Like the password itself, the link is NOT saved: only its SHA-256 hash (64 hex characters).
-- The link works 30 minutes and only once; a newer link makes the older ones unusable.
CREATE TABLE password_resets (
    reset_id    INTEGER PRIMARY KEY,
    user_id     INTEGER      NOT NULL,
    token_hash  VARCHAR(64)  NOT NULL UNIQUE CHECK (length(token_hash) = 64),
    created_at  TIMESTAMP    NOT NULL,
    expires_at  TIMESTAMP    NOT NULL,
    used_at     TIMESTAMP,                       -- NULL = can still be used; a date = used, or replaced by a newer link
    CHECK (expires_at > created_at),
    CHECK (used_at IS NULL OR used_at >= created_at),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE RESTRICT
);

-- E-mail confirmation and client password reset (Dias): a one-time link sent by e-mail.
-- Like password_resets, only the SHA-256 hash of the link is saved. purpose 'confirm' = confirm the e-mail
-- of a new account (sign-up of a client, invitation of an employee); 'reset' = a client forgot the password.
CREATE TABLE account_tokens (
    token_id    INTEGER PRIMARY KEY,
    purpose     VARCHAR(10)  NOT NULL CHECK (purpose IN ('confirm', 'reset')),
    kind        VARCHAR(10)  NOT NULL CHECK (kind IN ('user', 'client')),
    account_id  INTEGER      NOT NULL,          -- users.user_id or clients.client_id (see kind)
    email       VARCHAR(100) NOT NULL,          -- the address the link was sent to
    token_hash  VARCHAR(64)  NOT NULL UNIQUE CHECK (length(token_hash) = 64),
    created_at  TIMESTAMP    NOT NULL,
    expires_at  TIMESTAMP    NOT NULL,
    used_at     TIMESTAMP,                       -- NULL = can still be used
    CHECK (expires_at > created_at)
);

-- Account archive (Almas): the Admin archives a client or an employee and can restore him.
-- The account cannot log in while archived; his orders, tasks and history stay.
-- No FOREIGN KEY on purpose: kind + account_id point to CLIENTS (kind 'client') or USERS (kind 'employee').
-- version changes on every archive / restore, so a session opened before is closed at once.
CREATE TABLE account_archive (
    kind        TEXT    NOT NULL CHECK (kind IN ('client', 'employee')),
    account_id  INTEGER NOT NULL,
    version     TEXT    NOT NULL,
    deleted_at  TEXT,                            -- NULL = active again (restored); a date = archived
    deleted_by  INTEGER,                         -- the Admin who archived it
    reason      TEXT,
    PRIMARY KEY (kind, account_id)
);

-- History of order statuses (Akezhan): one row when the order is created and one row per status change.
CREATE TABLE order_status_history (
    history_id  INTEGER PRIMARY KEY,
    order_id    INTEGER      NOT NULL,
    old_status  VARCHAR(20)  CHECK (old_status IN ('New', 'Paid', 'Delivered', 'Cancelled')),  -- NULL = order created
    new_status  VARCHAR(20)  NOT NULL CHECK (new_status IN ('New', 'Paid', 'Delivered', 'Cancelled')),
    changed_at  TIMESTAMP    NOT NULL,
    changed_by  INTEGER,                         -- users.user_id; NULL = demo mode (nobody logged in)
    CHECK (old_status IS NULL OR old_status <> new_status),
    FOREIGN KEY (order_id)   REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (changed_by) REFERENCES users(user_id) ON DELETE RESTRICT
);

-- Audit: who did what and when (Dias). No FOREIGN KEY on purpose:
-- the history must stay even after a client or user is deleted.
CREATE TABLE audit_log (
    log_id      INTEGER PRIMARY KEY,
    created_at  TIMESTAMP    NOT NULL,
    actor_role  VARCHAR(20)  NOT NULL CHECK (actor_role IN ('Admin', 'Manager', 'Warehouse', 'User', 'Client', 'Guest')),
    actor_id    INTEGER,                         -- users.user_id or clients.client_id; NULL for a guest
    action      VARCHAR(200) NOT NULL,           -- e.g. POST /orders/new
    result      VARCHAR(20)  NOT NULL CHECK (result IN ('OK', 'Error', 'DB rejected', 'Login failed',
                                                         'Not found', 'Denied', 'Banned', 'Server error')),
    category    VARCHAR(20)  NOT NULL DEFAULT 'Other' CHECK (category IN ('Orders', 'Clients', 'Tasks', 'Warehouse',
                                                         'Login', 'Database', 'Security', 'Other')),
    http_status INTEGER,                         -- 200, 302, 403, 404, 429, 500
    detail      VARCHAR(300)                     -- the message the user saw, e.g. which rule failed
);

-- Soft delete (Almas): a deleted client keeps all orders and tasks (the history),
-- but the database does not accept NEW orders or tasks for him until he is restored.
CREATE TRIGGER no_new_order_for_deleted_client BEFORE INSERT ON orders
WHEN (SELECT deleted_at FROM clients WHERE client_id = NEW.client_id) IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'client is deleted (soft delete): restore the client first');
END;

CREATE TRIGGER no_new_task_for_deleted_client BEFORE INSERT ON tasks
WHEN (SELECT deleted_at FROM clients WHERE client_id = NEW.client_id) IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'client is deleted (soft delete): restore the client first');
END;

-- Account archive (Almas): the last active Admin can never lose the Admin role or be deleted,
-- and when a client or user row is deleted its archive row goes too.
CREATE TRIGGER archive_keep_admin_role BEFORE UPDATE OF role ON users
WHEN OLD.role = 'Admin' AND NEW.role <> 'Admin'
 AND NOT EXISTS (SELECT 1 FROM account_archive
                 WHERE kind = 'employee' AND account_id = OLD.user_id AND deleted_at IS NOT NULL)
 AND NOT EXISTS (SELECT 1 FROM users u
                 WHERE u.user_id <> OLD.user_id AND u.role = 'Admin' AND NOT EXISTS (
                     SELECT 1 FROM account_archive
                     WHERE kind = 'employee' AND account_id = u.user_id AND deleted_at IS NOT NULL))
BEGIN
    SELECT RAISE(ABORT, 'The last active Admin must remain active.');
END;

CREATE TRIGGER archive_keep_admin_account BEFORE DELETE ON users
WHEN OLD.role = 'Admin'
 AND NOT EXISTS (SELECT 1 FROM account_archive
                 WHERE kind = 'employee' AND account_id = OLD.user_id AND deleted_at IS NOT NULL)
 AND NOT EXISTS (SELECT 1 FROM users u
                 WHERE u.user_id <> OLD.user_id AND u.role = 'Admin' AND NOT EXISTS (
                     SELECT 1 FROM account_archive
                     WHERE kind = 'employee' AND account_id = u.user_id AND deleted_at IS NOT NULL))
BEGIN
    SELECT RAISE(ABORT, 'The last active Admin must remain active.');
END;

CREATE TRIGGER archive_cleanup_clients AFTER DELETE ON clients
BEGIN
    DELETE FROM account_archive WHERE kind = 'client' AND account_id = OLD.client_id;
END;

CREATE TRIGGER archive_cleanup_users AFTER DELETE ON users
BEGIN
    DELETE FROM account_archive WHERE kind = 'employee' AND account_id = OLD.user_id;
END;

-- Order of tasks (Assylbek). The DATABASE keeps the order, so no page and no script can skip a step.
-- 1) A task cannot become Done while a task it waits for is not Done.
CREATE TRIGGER task_waits_for_previous BEFORE UPDATE OF status ON tasks
WHEN NEW.status = 'Done' AND OLD.status <> 'Done'
 AND EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks p ON p.task_id = d.depends_on_task_id
             WHERE d.task_id = NEW.task_id AND p.status <> 'Done')
BEGIN
    SELECT RAISE(ABORT, 'task order: a task it waits for is not done yet');
END;

-- 2) A Done task cannot be reopened while a LATER task (that waits for it) is already Done.
CREATE TRIGGER task_keeps_order_on_reopen BEFORE UPDATE OF status ON tasks
WHEN OLD.status = 'Done' AND NEW.status <> 'Done'
 AND EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks n ON n.task_id = d.task_id
             WHERE d.depends_on_task_id = NEW.task_id AND n.status = 'Done')
BEGIN
    SELECT RAISE(ABORT, 'task order: a later task is already done, reopen it first');
END;

-- 3) No circle: A waits for B, B waits for C, so C cannot wait for A (it would wait forever).
--    WITH RECURSIVE follows the chain of tasks that the new "depends on" task waits for.
CREATE TRIGGER task_order_no_circle BEFORE INSERT ON task_dependencies
WHEN EXISTS (WITH RECURSIVE chain(id) AS (
                 SELECT NEW.depends_on_task_id
                 UNION
                 SELECT d.depends_on_task_id FROM task_dependencies d JOIN chain ON d.task_id = chain.id)
             SELECT 1 FROM chain WHERE id = NEW.task_id)
BEGIN
    SELECT RAISE(ABORT, 'task order: this link makes a circle, the tasks would wait for each other forever');
END;

-- 4) A task that is already Done cannot get a new "waits for" a task that is not Done.
CREATE TRIGGER task_order_not_after_done BEFORE INSERT ON task_dependencies
WHEN (SELECT status FROM tasks WHERE task_id = NEW.task_id) = 'Done'
 AND (SELECT status FROM tasks WHERE task_id = NEW.depends_on_task_id) <> 'Done'
BEGIN
    SELECT RAISE(ABORT, 'task order: this task is already done, it cannot wait for an open task');
END;

-- Several businesses (Almas, 2.9). The DATABASE keeps every record inside ONE business,
-- so a page with a mistake (or a request sent around the page) cannot mix two businesses.
-- A manager (or the person responsible for a task or a client) must work in the business of the client.
-- (If the client or the user does not exist, the trigger stays silent: the FOREIGN KEY rule answers.)
CREATE TRIGGER business_order_manager BEFORE INSERT ON orders
WHEN EXISTS (SELECT 1 FROM clients WHERE client_id = NEW.client_id)
 AND EXISTS (SELECT 1 FROM users WHERE user_id = NEW.user_id)
 AND NOT EXISTS (SELECT 1 FROM business_members m JOIN clients c ON c.business_id = m.business_id
                 WHERE c.client_id = NEW.client_id AND m.user_id = NEW.user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: the manager does not work in the business of this client');
END;

-- An order line: the product must be sold by the same business as the client of the order.
CREATE TRIGGER business_order_item_product BEFORE INSERT ON order_items
WHEN (SELECT p.business_id FROM products p WHERE p.product_id = NEW.product_id) <>
     (SELECT c.business_id FROM orders o JOIN clients c ON c.client_id = o.client_id WHERE o.order_id = NEW.order_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: this product belongs to another business');
END;

CREATE TRIGGER business_task_manager BEFORE INSERT ON tasks
WHEN EXISTS (SELECT 1 FROM clients WHERE client_id = NEW.client_id)
 AND EXISTS (SELECT 1 FROM users WHERE user_id = NEW.user_id)
 AND NOT EXISTS (SELECT 1 FROM business_members m JOIN clients c ON c.business_id = m.business_id
                 WHERE c.client_id = NEW.client_id AND m.user_id = NEW.user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: the manager does not work in the business of this client');
END;

CREATE TRIGGER business_task_reassign BEFORE UPDATE OF user_id ON tasks
WHEN NOT EXISTS (SELECT 1 FROM business_members m JOIN clients c ON c.business_id = m.business_id
                 WHERE c.client_id = NEW.client_id AND m.user_id = NEW.user_id)
 AND EXISTS (SELECT 1 FROM users WHERE user_id = NEW.user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: the manager does not work in the business of this client');
END;

CREATE TRIGGER business_client_manager BEFORE INSERT ON clients
WHEN EXISTS (SELECT 1 FROM users WHERE user_id = NEW.assigned_user_id)
 AND EXISTS (SELECT 1 FROM businesses WHERE business_id = NEW.business_id)
 AND NOT EXISTS (SELECT 1 FROM business_members
                 WHERE business_id = NEW.business_id AND user_id = NEW.assigned_user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: the manager does not work in the business of this client');
END;

-- A business always keeps at least one Admin (somebody must be able to invite people and see the report).
CREATE TRIGGER business_keeps_admin_role BEFORE UPDATE OF role ON business_members
WHEN OLD.role = 'Admin' AND NEW.role <> 'Admin'
 AND NOT EXISTS (SELECT 1 FROM business_members
                 WHERE business_id = OLD.business_id AND role = 'Admin' AND user_id <> OLD.user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: a business must keep at least one Admin');
END;

CREATE TRIGGER business_keeps_admin_member BEFORE DELETE ON business_members
WHEN OLD.role = 'Admin'
 AND NOT EXISTS (SELECT 1 FROM business_members
                 WHERE business_id = OLD.business_id AND role = 'Admin' AND user_id <> OLD.user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: a business must keep at least one Admin');
END;

-- A person cannot leave a business while clients of this business are still his (give them to somebody first).
CREATE TRIGGER business_member_keeps_clients BEFORE DELETE ON business_members
WHEN EXISTS (SELECT 1 FROM clients WHERE business_id = OLD.business_id AND assigned_user_id = OLD.user_id)
BEGIN
    SELECT RAISE(ABORT, 'business rule: this person still has clients in this business');
END;

-- ---------- Indexes (Akezhan) ----------
-- SQLite makes an index for every PRIMARY KEY and UNIQUE column, but NOT for foreign keys.
-- Without an index "all orders of client 101" reads the WHOLE orders table (SCAN);
-- with an index it jumps straight to the right rows (SEARCH ... USING INDEX). See the Reports page.
CREATE INDEX idx_orders_client         ON orders(client_id);
CREATE INDEX idx_orders_manager        ON orders(user_id);
CREATE INDEX idx_orders_date           ON orders(order_date);          -- reports by month
CREATE INDEX idx_order_items_order     ON order_items(order_id);
CREATE INDEX idx_order_items_product   ON order_items(product_id);
CREATE INDEX idx_tasks_client          ON tasks(client_id);
CREATE INDEX idx_tasks_manager         ON tasks(user_id);
CREATE INDEX idx_history_order         ON order_status_history(order_id);
CREATE INDEX idx_task_waits_for        ON task_dependencies(depends_on_task_id);
CREATE INDEX idx_password_resets_user  ON password_resets(user_id);
CREATE INDEX idx_clients_manager       ON clients(assigned_user_id);
CREATE INDEX idx_account_tokens_account ON account_tokens(kind, account_id);
CREATE INDEX idx_clients_business      ON clients(business_id);        -- 2.9: every list is "of one business"
CREATE INDEX idx_products_business     ON products(business_id);
CREATE INDEX idx_members_user          ON business_members(user_id);   -- "my businesses" for the switcher

-- PAYMENTS begin (client debts): added to a working database by db.add_new_tables(), so keep this block whole.
-- An order can be paid in parts (Cash, Kaspi, a bank transfer). Paid = SUM(amount); still owed = total_amount - paid.
-- A Delivered order that is not fully paid = a debt of the client ("в долг"). The "Paid" status pays the rest
-- ('Paid button'). Orders paid before this table existed get one payment of their total (db.fill_payments()).
CREATE TABLE payments (
    payment_id  INTEGER PRIMARY KEY,
    order_id    INTEGER       NOT NULL,
    amount      DECIMAL(10,2) NOT NULL CHECK (amount > 0),
    paid_at     DATE          NOT NULL,
    method      VARCHAR(20)   NOT NULL CHECK (method IN ('Cash', 'Kaspi', 'Bank transfer', 'Paid button')),
    user_id     INTEGER,                         -- who recorded it; NULL = demo mode
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)  REFERENCES users(user_id) ON DELETE RESTRICT
);
CREATE INDEX idx_payments_order ON payments(order_id);

-- A cancelled order takes no money; all payments of an order together are never more than its total.
CREATE TRIGGER no_payment_for_cancelled_order BEFORE INSERT ON payments
WHEN (SELECT status FROM orders WHERE order_id = NEW.order_id) = 'Cancelled'
BEGIN
    SELECT RAISE(ABORT, 'payment rule: the order is cancelled');
END;

CREATE TRIGGER payment_not_more_than_owed BEFORE INSERT ON payments
WHEN NEW.amount + (SELECT COALESCE(SUM(amount), 0) FROM payments WHERE order_id = NEW.order_id)
     > (SELECT total_amount FROM orders WHERE order_id = NEW.order_id)
BEGIN
    SELECT RAISE(ABORT, 'payment rule: more than the order still owes');
END;
-- PAYMENTS end

-- PURCHASES begin (Database 3.0, Akezhan): added to a working database by db.add_new_tables(), so keep this block whole.
-- SUPPLIERS: who brings the products of a business and in how many days (lead_days) – the "What to buy" page.
-- PRODUCTS.cost_price: the price we pay the supplier (NULL = not known yet); profit = price - cost_price.
-- BUSINESSES.vat_payer: 1 = the business pays VAT (НДС 16% in Kazakhstan from 2026): the invoice shows the VAT in the total.
CREATE TABLE suppliers (
    supplier_id  INTEGER PRIMARY KEY,
    business_id  INTEGER      NOT NULL,
    name         VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    phone        VARCHAR(12)  CHECK (phone IS NULL OR phone GLOB '+7[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
    lead_days    INTEGER      NOT NULL DEFAULT 3 CHECK (lead_days BETWEEN 1 AND 60),   -- days from our order to delivery
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT
);
CREATE INDEX idx_suppliers_business ON suppliers(business_id);
ALTER TABLE products ADD COLUMN cost_price DECIMAL(10,2) CHECK (cost_price IS NULL OR cost_price > 0);
ALTER TABLE products ADD COLUMN supplier_id INTEGER REFERENCES suppliers(supplier_id) ON DELETE RESTRICT;
CREATE INDEX idx_products_supplier ON products(supplier_id);
ALTER TABLE businesses ADD COLUMN vat_payer INTEGER NOT NULL DEFAULT 0 CHECK (vat_payer IN (0, 1));

-- A product gets a supplier only of ITS OWN business (like every other record, 2.9).
CREATE TRIGGER business_product_supplier BEFORE INSERT ON products
WHEN NEW.supplier_id IS NOT NULL
     AND (SELECT business_id FROM suppliers WHERE supplier_id = NEW.supplier_id) <> NEW.business_id
BEGIN
    SELECT RAISE(ABORT, 'business rule: the supplier works with another business');
END;

CREATE TRIGGER business_product_supplier_change BEFORE UPDATE OF supplier_id, business_id ON products
WHEN NEW.supplier_id IS NOT NULL
     AND (SELECT business_id FROM suppliers WHERE supplier_id = NEW.supplier_id) <> NEW.business_id
BEGIN
    SELECT RAISE(ABORT, 'business rule: the supplier works with another business');
END;
-- PURCHASES end

-- ---------- Views for the sales report (Akezhan) ----------
-- A VIEW is a saved SELECT: it keeps no copy of the data, so it is always up to date.
-- Cancelled orders are not sales, so every view leaves them out. "month" lets the page choose a period.
-- 2.9: every view has business_id, so the report shows only the chosen business.
CREATE VIEW v_sales_by_manager_month AS
SELECT c.business_id, u.user_id, u.full_name AS manager, strftime('%Y-%m', o.order_date) AS month,
       COUNT(*) AS orders, SUM(o.total_amount) AS revenue
FROM orders o
JOIN users u   ON u.user_id = o.user_id
JOIN clients c ON c.client_id = o.client_id
WHERE o.status <> 'Cancelled'
GROUP BY c.business_id, u.user_id, u.full_name, month;

CREATE VIEW v_product_sales AS
SELECT p.business_id, p.product_id, p.product_name, strftime('%Y-%m', o.order_date) AS month,
       SUM(oi.quantity) AS quantity, SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
GROUP BY p.business_id, p.product_id, p.product_name, month;

CREATE VIEW v_client_sales AS
SELECT c.business_id, c.client_id, c.full_name AS client, c.company_name, strftime('%Y-%m', o.order_date) AS month,
       COUNT(*) AS orders, SUM(o.total_amount) AS revenue, MAX(o.order_date) AS last_order
FROM orders o
JOIN clients c ON c.client_id = o.client_id
WHERE o.status <> 'Cancelled'
GROUP BY c.business_id, c.client_id, c.full_name, c.company_name, month;

-- Sample data
-- Two businesses of the same owner (Aida): the wholesale shop and her new print house (newspapers, paper, cards).
INSERT INTO businesses (business_id, name, created_at) VALUES
 (1, 'Connecta Wholesale', '2026-09-01 09:00'),
 (2, 'Aida Print House',   '2026-11-15 09:00');

INSERT INTO users (user_id, full_name, email, role, password_hash) VALUES
 (1, 'Aida Owner',     'owner@example.kz',   'Admin',
  'scrypt:32768:8:1$pDFqFMj6xRDq4SLy$4d9a61f2954c6e2b21c41a70c7152b21b2173498adb774be1fae2c9df04e1fb267c44556611e40bfbf2cd1f5302931084951beffdb452eaccc1c51118279807c'),
 (2, 'Dana Manager',   'dana@example.kz',    'Manager',
  'scrypt:32768:8:1$HxoYIFJGayZpcCVu$1396c137e231f783048be5c867ac871a373f33d23a7dfe0eb8cbec721466a5474da67a8c3f7d6e02b3ed9bce74b83e9a1c3a8e1b0008d26cbd3213ce0877b844'),
 (3, 'Timur Manager',  'timur@example.kz',   'Manager',
  'scrypt:32768:8:1$zLBkqb5ZhyI8tE68$91ca70b0b2c1924f9374360cd21c87e38108baab82d565dc5058a8103c7b7ee3ad8e11275f330abc720ccdcce8a0a5f8836fa8c166e12f6289f9aacda79341f3'),
 (4, 'Erlan Storekeeper', 'store@example.kz', 'Warehouse',
  'scrypt:32768:8:1$7URLZGOzV5AIYE2W$0cfcbbb5078f02c5b6fb66364fae290405d548b5a2d4c696aed9a9e747899a04b55e906a960ad205a55311f57cd808d5f8090ca70d99f3691d370bbfaa1cff43');

-- The owner can log in with her e-mail OR her phone (2.9)
UPDATE users SET phone = '+77010000100' WHERE user_id = 1;

-- Who works where: Aida is Admin in both businesses, Timur is a manager in both,
-- Dana and the storekeeper work only in the wholesale shop.
INSERT INTO business_members (business_id, user_id, role) VALUES
 (1, 1, 'Admin'), (1, 2, 'Manager'), (1, 3, 'Manager'), (1, 4, 'Warehouse'),
 (2, 1, 'Admin'), (2, 3, 'Manager');

INSERT INTO clients (client_id, full_name, phone, company_name, assigned_user_id, created_at, password_hash, email) VALUES
 (101, 'Aru Flowers',       '+77010000001', 'Aru Flowers LLP',  2, '2026-09-01',
  'scrypt:32768:8:1$SD7rn0n3Vx9kB2rj$fd41e74ab185433f6e32369ac9aad9a7516cc1431a8a7e895be051ec6b4fb73a611742e4052a025d8b6ede399009074b22f8ac30791de3a46da6962005f7bffb', 'aru@example.kz'),
 (102, 'Nurlan Auto',       '+77010000002', 'Nurlan Auto Service', 2, '2026-09-05',
  'scrypt:32768:8:1$Ym9443mtOZCQC5BX$ffbc72c6f8d1fc698b2ee3e958719c945dbf76b829d30f9533d619c828a681851bddf622355e03499b799df29e4d13f69b4cd806bd8c19332fdab22d6c7e33a3', 'nurlan@example.kz'),
 (103, 'Sunny Cafe',        '+77010000003', 'Sunny Cafe',       3, '2026-09-10',
  'scrypt:32768:8:1$zvzKc5uOyXiuImLi$c0888d243e07046c2cee55dbe6bc7b7b054c85ef48232561804747bd9b5e4309d53760c953050d47706e43d23983dca4cd645b2665415590bff5123846361fa6', 'sunny@example.kz'),
 (104, 'Green Market',      '+77010000004', NULL,               3, '2026-09-20',
  NULL, NULL);   -- Green Market has no online account

-- BIN of the three companies (12 digits, the last one is the check digit: see the CHECK rule clients_bin_check)
UPDATE clients SET bin = '180340012346' WHERE client_id = 101;
UPDATE clients SET bin = '151140025675' WHERE client_id = 102;
UPDATE clients SET bin = '200640038911' WHERE client_id = 103;

-- The sample accounts were made by the Admin, so their e-mails count as confirmed
UPDATE users SET email_confirmed_at = '2026-09-01 09:00';
UPDATE clients SET email_confirmed_at = created_at || ' 09:00' WHERE email IS NOT NULL;

INSERT INTO products (product_id, product_name, price, stock_quantity, barcode) VALUES
 (1, 'Roses (pack of 25)',   12500, 40, '4870123000012'),
 (2, 'Gift box',              3000, 8,  '4870123000029'),
 (3, 'Car oil 5L',           18000, 15, '4870123000036'),
 (4, 'Coffee beans 1kg',      9500, 25, '4870123000043');

-- PURCHASE DEMO begin (3.0): suppliers, cost prices, VAT payers of the sample data (seed/add_more_demo_data.py --purchases
-- puts the same rows into a working database). Supplier 4 brings paper to the print house (business 2).
INSERT INTO suppliers (supplier_id, business_id, name, phone, lead_days) VALUES
 (1, 1, 'Almaty Flower Market', '+77017001001', 2),
 (2, 1, 'KazOil Distribution',  '+77017001002', 5),
 (3, 1, 'Coffee and Tea Trade', '+77017001003', 4),
 (4, 2, 'Paper World Almaty',   '+77017002001', 3);
UPDATE products SET cost_price = 9000,  supplier_id = 1 WHERE product_id = 1;
UPDATE products SET cost_price = 1900,  supplier_id = 1 WHERE product_id = 2;
UPDATE products SET cost_price = 13500, supplier_id = 2 WHERE product_id = 3;
UPDATE products SET cost_price = 6600,  supplier_id = 3 WHERE product_id = 4;
-- The wholesale shop pays VAT, the print house does not.
UPDATE businesses SET vat_payer = 1 WHERE business_id = 1;
-- PURCHASE DEMO end

INSERT INTO orders VALUES
 (5001, 101, 2, '2026-10-12', '2026-10-14', 'Delivered', 28000),
 (5002, 102, 2, '2026-10-15', '2026-10-17', 'Paid',      126000),
 (5003, 103, 3, '2026-10-20', '2026-10-21', 'New',       19000),
 (5004, 101, 2, '2026-10-22', '2026-10-24', 'New',       37500);

INSERT INTO order_status_history VALUES
 (1, 5001, NULL,  'New',       '2026-10-12 10:05', 2),
 (2, 5001, 'New', 'Paid',      '2026-10-13 09:30', 2),
 (3, 5001, 'Paid', 'Delivered', '2026-10-14 16:00', 2),
 (4, 5002, NULL,  'New',       '2026-10-15 11:20', 2),
 (5, 5002, 'New', 'Paid',      '2026-10-16 12:00', 2),
 (6, 5003, NULL,  'New',       '2026-10-20 14:45', 3),
 (7, 5004, NULL,  'New',       '2026-10-22 10:10', 2);

INSERT INTO order_items VALUES
 (1, 5001, 1, 2, 12500),
 (2, 5001, 2, 1, 3000),
 (3, 5002, 3, 7, 18000),
 (4, 5003, 4, 2, 9500),
 (5, 5004, 1, 3, 12500);

INSERT INTO tasks VALUES
 (1, 101, 2, 'Call Aru Flowers about the next order', '2026-10-27 11:00', 'Open'),
 (2, 103, 3, 'Confirm delivery time with Sunny Cafe', '2026-10-21 10:00', 'Done'),
 (3, 104, 3, 'Send price list to Green Market',       '2026-10-23 15:00', 'Overdue');

-- The second business, Aida Print House (2.9), starts EMPTY on purpose: in the demo the owner switches to it
-- and adds the first client, product and order herself – and sees that the wholesale data is not there.

-- Example question 1: Which orders are bigger than 100,000 tenge? (VIP clients)
-- SELECT order_id, client_id, total_amount FROM orders WHERE total_amount > 100000;

-- Example question 2: Which clients and phones have open or overdue tasks?
-- SELECT c.full_name, c.phone, t.title, t.due_time
-- FROM tasks t JOIN clients c ON t.client_id = c.client_id
-- WHERE t.status <> 'Done';

-- Example transaction: create one order (all steps succeed together or none)
-- BEGIN;
-- INSERT INTO orders VALUES (5005, 104, 3, '2026-10-25', '2026-10-27', 'New', 19000);
-- INSERT INTO order_items VALUES (6, 5005, 4, 2, 9500);
-- UPDATE products SET stock_quantity = stock_quantity - 2 WHERE product_id = 4;
-- INSERT INTO order_status_history VALUES (12, 5005, NULL, 'New', '2026-10-25 10:00', 3);
-- COMMIT;   -- if any step fails: ROLLBACK;

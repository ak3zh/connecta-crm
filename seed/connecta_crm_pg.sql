-- Connecta CRM - the SAME database for PostgreSQL (Dias). Version 2.8 (week of 2026-11-27).
-- connecta_crm.sql is for SQLite (demo, tests); this file is for a real PostgreSQL server (Neon / Supabase / own server).
-- The same tables, keys, CHECK rules, triggers, views and indexes – written in PostgreSQL syntax:
--   SQLite  RAISE(ABORT, '...')       -> PostgreSQL  RAISE EXCEPTION '...' in a trigger FUNCTION (PL/pgSQL)
--   SQLite  phone GLOB '+7[0-9]...'   -> PostgreSQL  phone ~ '^\+7[0-9]{10}$' (regular expression)
--   SQLite  strftime('%Y-%m', date)   -> PostgreSQL  to_char(date, 'YYYY-MM')
--   SQLite  INTEGER PRIMARY KEY (next number by itself) -> DEFAULT next_id(...) (the biggest number + 1)
-- Version 2.8 (both files): e-mail confirmation – CLIENTS.email, email_confirmed_at, ACCOUNT_TOKENS.
-- Version 2.9 (both files): several businesses – BUSINESSES, BUSINESS_MEMBERS, CLIENTS.business_id,
--              PRODUCTS.business_id, USERS.phone, triggers that keep every record inside one business.
-- Version 3.0 (both files): PAYMENTS (client debts); SUPPLIERS, PRODUCTS.cost_price / supplier_id, BUSINESSES.vat_payer.
-- Demo password for every sample account: demo1234 (fictional demo data only; stored only as a scrypt hash;
--   on the working site on the internet these passwords were changed)

-- ---------- helper functions ----------
-- The next free number of a table (like SQLite: the biggest id + 1)
CREATE FUNCTION next_id(tbl text, col text) RETURNS integer LANGUAGE plpgsql AS $$
DECLARE n integer;
BEGIN
    EXECUTE format('SELECT COALESCE(MAX(%I), 0) + 1 FROM %I', col, tbl) INTO n;
    RETURN n;
END $$;

-- A GLOB pattern (* = any text, ? = one character) as a SIMILAR TO pattern (% and _)
CREATE FUNCTION glob_to_similar(p text) RETURNS text IMMUTABLE LANGUAGE sql AS $$
    SELECT replace(replace(p, '*', '%'), '?', '_')
$$;

-- strftime('%Y-%m', order_date) works in both databases (the pages use it)
CREATE FUNCTION strftime(fmt text, d timestamp) RETURNS text IMMUTABLE LANGUAGE sql AS $$
    SELECT to_char(d, replace(replace(replace(replace(replace(replace(fmt,
        '%Y', 'YYYY'), '%m', 'MM'), '%d', 'DD'), '%H', 'HH24'), '%M', 'MI'), '%S', 'SS'))
$$;

-- SUM(stock_quantity = 0) counts rows in SQLite (true = 1); the same in PostgreSQL
CREATE FUNCTION add_true(total bigint, flag boolean) RETURNS bigint IMMUTABLE LANGUAGE sql AS $$
    SELECT COALESCE(total, 0) + CASE WHEN flag THEN 1 ELSE 0 END
$$;
CREATE AGGREGATE sum(boolean) (SFUNC = add_true, STYPE = bigint);

-- ---------- tables ----------
CREATE TABLE businesses (
    business_id   INTEGER PRIMARY KEY DEFAULT next_id('businesses', 'business_id'),
    name          VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    created_at    TIMESTAMP(0) NOT NULL
);

CREATE TABLE users (
    user_id       INTEGER PRIMARY KEY DEFAULT next_id('users', 'user_id'),
    full_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(100) NOT NULL UNIQUE CONSTRAINT users_email_check CHECK (email LIKE '_%@_%._%'),
    role          VARCHAR(20)  NOT NULL CHECK (role IN ('Admin', 'Manager', 'Warehouse', 'User')),
    password_hash VARCHAR(200) NOT NULL,          -- never the password itself
    email_confirmed_at TIMESTAMP(0),              -- NULL = the e-mail is not confirmed yet: cannot log in
    phone         VARCHAR(12)  UNIQUE CONSTRAINT users_phone_check CHECK (phone ~ '^\+7[0-9]{10}$')   -- 2.9
);

CREATE TABLE business_members (
    business_id   INTEGER     NOT NULL,
    user_id       INTEGER     NOT NULL,
    role          VARCHAR(20) NOT NULL CHECK (role IN ('Admin', 'Manager', 'Warehouse')),
    PRIMARY KEY (business_id, user_id),
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)     REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE clients (
    client_id         INTEGER PRIMARY KEY DEFAULT next_id('clients', 'client_id'),
    full_name         VARCHAR(100) NOT NULL,
    phone             VARCHAR(12)  NOT NULL UNIQUE
                      CONSTRAINT clients_phone_check CHECK (phone ~ '^\+7[0-9]{10}$'),
    company_name      VARCHAR(100),               -- NULL allowed: a private person has no company
    assigned_user_id  INTEGER      NOT NULL,
    created_at        DATE         NOT NULL,
    password_hash     VARCHAR(200),               -- NULL = the client has no online account yet
    deleted_at        TIMESTAMP(0),               -- soft delete: NULL = active; a date = deleted (can be restored)
    email             VARCHAR(100) UNIQUE CONSTRAINT clients_email_check CHECK (email LIKE '_%@_%._%'),
    email_confirmed_at TIMESTAMP(0),              -- NULL = not confirmed (a client who registered online cannot log in yet)
    business_id       INTEGER      NOT NULL DEFAULT 1,   -- 2.9
    -- BIN of a company / IIN of a person: 12 digits, the last one is a check digit (weights 1..11, mod 11); NULL = not given
    bin               VARCHAR(12)  CONSTRAINT clients_bin_check CHECK (bin IS NULL OR CASE WHEN bin ~ '^[0-9]{12}$' THEN
                        CASE (1*CAST(substr(bin, 1, 1) AS INTEGER) + 2*CAST(substr(bin, 2, 1) AS INTEGER) + 3*CAST(substr(bin, 3, 1) AS INTEGER) + 4*CAST(substr(bin, 4, 1) AS INTEGER) + 5*CAST(substr(bin, 5, 1) AS INTEGER) + 6*CAST(substr(bin, 6, 1) AS INTEGER) + 7*CAST(substr(bin, 7, 1) AS INTEGER) + 8*CAST(substr(bin, 8, 1) AS INTEGER) + 9*CAST(substr(bin, 9, 1) AS INTEGER) + 10*CAST(substr(bin, 10, 1) AS INTEGER) + 11*CAST(substr(bin, 11, 1) AS INTEGER)) % 11
                        WHEN 10 THEN (3*CAST(substr(bin, 1, 1) AS INTEGER) + 4*CAST(substr(bin, 2, 1) AS INTEGER) + 5*CAST(substr(bin, 3, 1) AS INTEGER) + 6*CAST(substr(bin, 4, 1) AS INTEGER) + 7*CAST(substr(bin, 5, 1) AS INTEGER) + 8*CAST(substr(bin, 6, 1) AS INTEGER) + 9*CAST(substr(bin, 7, 1) AS INTEGER) + 10*CAST(substr(bin, 8, 1) AS INTEGER) + 11*CAST(substr(bin, 9, 1) AS INTEGER) + 1*CAST(substr(bin, 10, 1) AS INTEGER) + 2*CAST(substr(bin, 11, 1) AS INTEGER)) % 11 = CAST(substr(bin, 12, 1) AS INTEGER)
                        WHEN CAST(substr(bin, 12, 1) AS INTEGER) THEN TRUE ELSE FALSE END
                        ELSE FALSE END),
    FOREIGN KEY (assigned_user_id) REFERENCES users(user_id) ON DELETE RESTRICT,
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT
);

CREATE TABLE products (
    product_id      INTEGER PRIMARY KEY DEFAULT next_id('products', 'product_id'),
    product_name    VARCHAR(100)  NOT NULL,
    price           DECIMAL(10,2) NOT NULL CHECK (price > 0),
    stock_quantity  INTEGER       NOT NULL CHECK (stock_quantity >= 0),
    barcode         VARCHAR(13)   NOT NULL UNIQUE
                    CONSTRAINT products_barcode_check CHECK (barcode ~ '^[0-9]{13}$'),
    business_id     INTEGER       NOT NULL DEFAULT 1,   -- 2.9
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT
);

CREATE TABLE orders (
    order_id       INTEGER PRIMARY KEY DEFAULT next_id('orders', 'order_id'),
    client_id      INTEGER       NOT NULL,
    user_id        INTEGER       NOT NULL,
    order_date     DATE          NOT NULL,
    delivery_date  DATE          NOT NULL,
    status         VARCHAR(20)   NOT NULL CHECK (status IN ('New', 'Paid', 'Delivered', 'Cancelled')),
    total_amount   DECIMAL(10,2) NOT NULL CHECK (total_amount > 0),
    CONSTRAINT orders_delivery_check CHECK (delivery_date >= order_date),
    FOREIGN KEY (client_id) REFERENCES clients(client_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)   REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE order_items (
    order_item_id  INTEGER PRIMARY KEY DEFAULT next_id('order_items', 'order_item_id'),
    order_id       INTEGER       NOT NULL,
    product_id     INTEGER       NOT NULL,
    quantity       INTEGER       NOT NULL CHECK (quantity > 0),
    unit_price     DECIMAL(10,2) NOT NULL CHECK (unit_price > 0),
    FOREIGN KEY (order_id)   REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE RESTRICT
);

CREATE TABLE tasks (
    task_id    INTEGER PRIMARY KEY DEFAULT next_id('tasks', 'task_id'),
    client_id  INTEGER      NOT NULL,
    user_id    INTEGER      NOT NULL,
    title      VARCHAR(150) NOT NULL,
    due_time   TIMESTAMP(0) NOT NULL,
    status     VARCHAR(20)  NOT NULL CHECK (status IN ('Open', 'Done', 'Overdue')),
    FOREIGN KEY (client_id) REFERENCES clients(client_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)   REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE task_dependencies (
    task_id             INTEGER NOT NULL,
    depends_on_task_id  INTEGER NOT NULL,
    PRIMARY KEY (task_id, depends_on_task_id),
    CONSTRAINT task_dependencies_self_check CHECK (task_id <> depends_on_task_id),
    FOREIGN KEY (task_id)            REFERENCES tasks(task_id) ON DELETE RESTRICT,
    FOREIGN KEY (depends_on_task_id) REFERENCES tasks(task_id) ON DELETE RESTRICT
);

CREATE TABLE password_resets (
    reset_id    INTEGER PRIMARY KEY DEFAULT next_id('password_resets', 'reset_id'),
    user_id     INTEGER      NOT NULL,
    token_hash  VARCHAR(64)  NOT NULL UNIQUE CHECK (length(token_hash) = 64),
    created_at  TIMESTAMP(0) NOT NULL,
    expires_at  TIMESTAMP(0) NOT NULL,
    used_at     TIMESTAMP(0),
    CONSTRAINT password_resets_expires_check CHECK (expires_at > created_at),
    CONSTRAINT password_resets_used_check CHECK (used_at IS NULL OR used_at >= created_at),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE RESTRICT
);

-- E-mail confirmation and client password reset (Dias): a one-time link, only its SHA-256 hash is saved.
CREATE TABLE account_tokens (
    token_id    INTEGER PRIMARY KEY DEFAULT next_id('account_tokens', 'token_id'),
    purpose     VARCHAR(10)  NOT NULL CHECK (purpose IN ('confirm', 'reset')),
    kind        VARCHAR(10)  NOT NULL CHECK (kind IN ('user', 'client')),
    account_id  INTEGER      NOT NULL,          -- users.user_id or clients.client_id (see kind)
    email       VARCHAR(100) NOT NULL,          -- the address the link was sent to
    token_hash  VARCHAR(64)  NOT NULL UNIQUE CHECK (length(token_hash) = 64),
    created_at  TIMESTAMP(0) NOT NULL,
    expires_at  TIMESTAMP(0) NOT NULL,
    used_at     TIMESTAMP(0),                   -- NULL = can still be used
    CONSTRAINT account_tokens_expires_check CHECK (expires_at > created_at)
);

CREATE TABLE account_archive (
    kind        TEXT    NOT NULL CHECK (kind IN ('client', 'employee')),
    account_id  INTEGER NOT NULL,
    version     TEXT    NOT NULL,
    deleted_at  TEXT,
    deleted_by  INTEGER,
    reason      TEXT,
    PRIMARY KEY (kind, account_id)
);

CREATE TABLE order_status_history (
    history_id  INTEGER PRIMARY KEY DEFAULT next_id('order_status_history', 'history_id'),
    order_id    INTEGER      NOT NULL,
    old_status  VARCHAR(20)  CHECK (old_status IN ('New', 'Paid', 'Delivered', 'Cancelled')),
    new_status  VARCHAR(20)  NOT NULL CHECK (new_status IN ('New', 'Paid', 'Delivered', 'Cancelled')),
    changed_at  TIMESTAMP(0) NOT NULL,
    changed_by  INTEGER,
    CONSTRAINT order_status_history_change_check CHECK (old_status IS NULL OR old_status <> new_status),
    FOREIGN KEY (order_id)   REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (changed_by) REFERENCES users(user_id) ON DELETE RESTRICT
);

CREATE TABLE audit_log (
    log_id      INTEGER PRIMARY KEY DEFAULT next_id('audit_log', 'log_id'),
    created_at  TIMESTAMP(0) NOT NULL,
    actor_role  VARCHAR(20)  NOT NULL CHECK (actor_role IN ('Admin', 'Manager', 'Warehouse', 'User', 'Client', 'Guest')),
    actor_id    INTEGER,
    action      VARCHAR(200) NOT NULL,
    result      VARCHAR(20)  NOT NULL CHECK (result IN ('OK', 'Error', 'DB rejected', 'Login failed',
                                                         'Not found', 'Denied', 'Banned', 'Server error')),
    category    VARCHAR(20)  NOT NULL DEFAULT 'Other' CHECK (category IN ('Orders', 'Clients', 'Tasks', 'Warehouse',
                                                         'Login', 'Database', 'Security', 'Other')),
    http_status INTEGER,
    detail      VARCHAR(300)
);

-- ---------- triggers (the same rules as in SQLite) ----------
CREATE FUNCTION no_new_row_for_deleted_client() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT deleted_at FROM clients WHERE client_id = NEW.client_id) IS NOT NULL THEN
        RAISE EXCEPTION 'client is deleted (soft delete): restore the client first';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER no_new_order_for_deleted_client BEFORE INSERT ON orders
    FOR EACH ROW EXECUTE FUNCTION no_new_row_for_deleted_client();
CREATE TRIGGER no_new_task_for_deleted_client BEFORE INSERT ON tasks
    FOR EACH ROW EXECUTE FUNCTION no_new_row_for_deleted_client();

CREATE FUNCTION archive_keep_admin() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.role = 'Admin' AND (TG_OP = 'DELETE' OR NEW.role <> 'Admin')
       AND NOT EXISTS (SELECT 1 FROM account_archive
                       WHERE kind = 'employee' AND account_id = OLD.user_id AND deleted_at IS NOT NULL)
       AND NOT EXISTS (SELECT 1 FROM users u
                       WHERE u.user_id <> OLD.user_id AND u.role = 'Admin' AND NOT EXISTS (
                           SELECT 1 FROM account_archive
                           WHERE kind = 'employee' AND account_id = u.user_id AND deleted_at IS NOT NULL)) THEN
        RAISE EXCEPTION 'The last active Admin must remain active.';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER archive_keep_admin_role BEFORE UPDATE OF role ON users
    FOR EACH ROW EXECUTE FUNCTION archive_keep_admin();
CREATE TRIGGER archive_keep_admin_account BEFORE DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION archive_keep_admin();

CREATE FUNCTION archive_cleanup() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_TABLE_NAME = 'clients' THEN
        DELETE FROM account_archive WHERE kind = 'client' AND account_id = OLD.client_id;
    ELSE
        DELETE FROM account_archive WHERE kind = 'employee' AND account_id = OLD.user_id;
    END IF;
    RETURN OLD;
END $$;
CREATE TRIGGER archive_cleanup_clients AFTER DELETE ON clients
    FOR EACH ROW EXECUTE FUNCTION archive_cleanup();
CREATE TRIGGER archive_cleanup_users AFTER DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION archive_cleanup();

CREATE FUNCTION task_order_on_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status = 'Done' AND OLD.status <> 'Done'
       AND EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks p ON p.task_id = d.depends_on_task_id
                   WHERE d.task_id = NEW.task_id AND p.status <> 'Done') THEN
        RAISE EXCEPTION 'task order: a task it waits for is not done yet';
    END IF;
    IF OLD.status = 'Done' AND NEW.status <> 'Done'
       AND EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks n ON n.task_id = d.task_id
                   WHERE d.depends_on_task_id = NEW.task_id AND n.status = 'Done') THEN
        RAISE EXCEPTION 'task order: a later task is already done, reopen it first';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER task_waits_for_previous BEFORE UPDATE OF status ON tasks
    FOR EACH ROW EXECUTE FUNCTION task_order_on_status();

CREATE FUNCTION task_order_on_link() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (WITH RECURSIVE chain(id) AS (
                   SELECT NEW.depends_on_task_id
                   UNION
                   SELECT d.depends_on_task_id FROM task_dependencies d JOIN chain ON d.task_id = chain.id)
               SELECT 1 FROM chain WHERE id = NEW.task_id) THEN
        RAISE EXCEPTION 'task order: this link makes a circle, the tasks would wait for each other forever';
    END IF;
    IF (SELECT status FROM tasks WHERE task_id = NEW.task_id) = 'Done'
       AND (SELECT status FROM tasks WHERE task_id = NEW.depends_on_task_id) <> 'Done' THEN
        RAISE EXCEPTION 'task order: this task is already done, it cannot wait for an open task';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER task_order_no_circle BEFORE INSERT ON task_dependencies
    FOR EACH ROW EXECUTE FUNCTION task_order_on_link();

-- Several businesses (2.9): every order, order line, task and client stays inside ONE business
CREATE FUNCTION business_manager_check() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM clients WHERE client_id = NEW.client_id)
       AND EXISTS (SELECT 1 FROM users WHERE user_id = NEW.user_id)
       AND NOT EXISTS (SELECT 1 FROM business_members m JOIN clients c ON c.business_id = m.business_id
                       WHERE c.client_id = NEW.client_id AND m.user_id = NEW.user_id) THEN
        RAISE EXCEPTION 'business rule: the manager does not work in the business of this client';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER business_order_manager BEFORE INSERT ON orders
    FOR EACH ROW EXECUTE FUNCTION business_manager_check();
CREATE TRIGGER business_task_manager BEFORE INSERT ON tasks
    FOR EACH ROW EXECUTE FUNCTION business_manager_check();
CREATE TRIGGER business_task_reassign BEFORE UPDATE OF user_id ON tasks
    FOR EACH ROW EXECUTE FUNCTION business_manager_check();

CREATE FUNCTION business_order_item_check() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT p.business_id FROM products p WHERE p.product_id = NEW.product_id) <>
       (SELECT c.business_id FROM orders o JOIN clients c ON c.client_id = o.client_id WHERE o.order_id = NEW.order_id) THEN
        RAISE EXCEPTION 'business rule: this product belongs to another business';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER business_order_item_product BEFORE INSERT ON order_items
    FOR EACH ROW EXECUTE FUNCTION business_order_item_check();

CREATE FUNCTION business_client_check() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM users WHERE user_id = NEW.assigned_user_id)
       AND EXISTS (SELECT 1 FROM businesses WHERE business_id = NEW.business_id)
       AND NOT EXISTS (SELECT 1 FROM business_members
                       WHERE business_id = NEW.business_id AND user_id = NEW.assigned_user_id) THEN
        RAISE EXCEPTION 'business rule: the manager does not work in the business of this client';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER business_client_manager BEFORE INSERT ON clients
    FOR EACH ROW EXECUTE FUNCTION business_client_check();

CREATE FUNCTION business_keeps_admin() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.role = 'Admin' AND (TG_OP = 'DELETE' OR NEW.role <> 'Admin')
       AND NOT EXISTS (SELECT 1 FROM business_members
                       WHERE business_id = OLD.business_id AND role = 'Admin' AND user_id <> OLD.user_id) THEN
        RAISE EXCEPTION 'business rule: a business must keep at least one Admin';
    END IF;
    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
END $$;
CREATE TRIGGER business_keeps_admin_role BEFORE UPDATE OF role ON business_members
    FOR EACH ROW EXECUTE FUNCTION business_keeps_admin();
CREATE TRIGGER business_keeps_admin_member BEFORE DELETE ON business_members
    FOR EACH ROW EXECUTE FUNCTION business_keeps_admin();

CREATE FUNCTION business_member_clients() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM clients WHERE business_id = OLD.business_id AND assigned_user_id = OLD.user_id) THEN
        RAISE EXCEPTION 'business rule: this person still has clients in this business';
    END IF;
    RETURN OLD;
END $$;
CREATE TRIGGER business_member_keeps_clients BEFORE DELETE ON business_members
    FOR EACH ROW EXECUTE FUNCTION business_member_clients();

-- ---------- indexes ----------
CREATE INDEX idx_orders_client         ON orders(client_id);
CREATE INDEX idx_orders_manager        ON orders(user_id);
CREATE INDEX idx_orders_date           ON orders(order_date);
CREATE INDEX idx_order_items_order     ON order_items(order_id);
CREATE INDEX idx_order_items_product   ON order_items(product_id);
CREATE INDEX idx_tasks_client          ON tasks(client_id);
CREATE INDEX idx_tasks_manager         ON tasks(user_id);
CREATE INDEX idx_history_order         ON order_status_history(order_id);
CREATE INDEX idx_task_waits_for        ON task_dependencies(depends_on_task_id);
CREATE INDEX idx_password_resets_user  ON password_resets(user_id);
CREATE INDEX idx_clients_manager       ON clients(assigned_user_id);
CREATE INDEX idx_account_tokens_account ON account_tokens(kind, account_id);
CREATE INDEX idx_clients_business      ON clients(business_id);
CREATE INDEX idx_products_business     ON products(business_id);
CREATE INDEX idx_members_user          ON business_members(user_id);

-- PAYMENTS begin (client debts): added to a working database by db.add_new_tables(), so keep this block whole.
-- The same table and rules as in connecta_crm.sql.
CREATE TABLE payments (
    payment_id  INTEGER PRIMARY KEY DEFAULT next_id('payments', 'payment_id'),
    order_id    INTEGER       NOT NULL,
    amount      DECIMAL(10,2) NOT NULL CHECK (amount > 0),
    paid_at     DATE          NOT NULL,
    method      VARCHAR(20)   NOT NULL CHECK (method IN ('Cash', 'Kaspi', 'Bank transfer', 'Paid button')),
    user_id     INTEGER,
    FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE RESTRICT,
    FOREIGN KEY (user_id)  REFERENCES users(user_id) ON DELETE RESTRICT
);
CREATE INDEX idx_payments_order ON payments(order_id);

CREATE FUNCTION payment_rules() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT status FROM orders WHERE order_id = NEW.order_id) = 'Cancelled' THEN
        RAISE EXCEPTION 'payment rule: the order is cancelled';
    END IF;
    IF NEW.amount + (SELECT COALESCE(SUM(amount), 0) FROM payments WHERE order_id = NEW.order_id)
       > (SELECT total_amount FROM orders WHERE order_id = NEW.order_id) THEN
        RAISE EXCEPTION 'payment rule: more than the order still owes';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER payment_not_more_than_owed BEFORE INSERT ON payments
    FOR EACH ROW EXECUTE FUNCTION payment_rules();
-- PAYMENTS end

-- PURCHASES begin (Database 3.0): added to a working database by db.add_new_tables(), so keep this block whole.
-- The same table, columns and rule as in connecta_crm.sql.
CREATE TABLE suppliers (
    supplier_id  INTEGER PRIMARY KEY DEFAULT next_id('suppliers', 'supplier_id'),
    business_id  INTEGER      NOT NULL,
    name         VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    phone        VARCHAR(12)  CONSTRAINT suppliers_phone_check CHECK (phone IS NULL OR phone ~ '^\+7[0-9]{10}$'),
    lead_days    INTEGER      NOT NULL DEFAULT 3 CHECK (lead_days BETWEEN 1 AND 60),
    FOREIGN KEY (business_id) REFERENCES businesses(business_id) ON DELETE RESTRICT
);
CREATE INDEX idx_suppliers_business ON suppliers(business_id);
ALTER TABLE products ADD COLUMN cost_price DECIMAL(10,2) CHECK (cost_price IS NULL OR cost_price > 0);
ALTER TABLE products ADD COLUMN supplier_id INTEGER REFERENCES suppliers(supplier_id) ON DELETE RESTRICT;
CREATE INDEX idx_products_supplier ON products(supplier_id);
ALTER TABLE businesses ADD COLUMN vat_payer INTEGER NOT NULL DEFAULT 0 CHECK (vat_payer IN (0, 1));

CREATE FUNCTION business_product_supplier_check() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.supplier_id IS NOT NULL
       AND (SELECT business_id FROM suppliers WHERE supplier_id = NEW.supplier_id) <> NEW.business_id THEN
        RAISE EXCEPTION 'business rule: the supplier works with another business';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER business_product_supplier BEFORE INSERT OR UPDATE OF supplier_id, business_id ON products
    FOR EACH ROW EXECUTE FUNCTION business_product_supplier_check();
-- PURCHASES end

-- ---------- views for the sales report ----------
CREATE VIEW v_sales_by_manager_month AS
SELECT c.business_id, u.user_id, u.full_name AS manager, to_char(o.order_date, 'YYYY-MM') AS month,
       COUNT(*) AS orders, SUM(o.total_amount) AS revenue
FROM orders o
JOIN users u   ON u.user_id = o.user_id
JOIN clients c ON c.client_id = o.client_id
WHERE o.status <> 'Cancelled'
GROUP BY c.business_id, u.user_id, u.full_name, month;

CREATE VIEW v_product_sales AS
SELECT p.business_id, p.product_id, p.product_name, to_char(o.order_date, 'YYYY-MM') AS month,
       SUM(oi.quantity) AS quantity, SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
GROUP BY p.business_id, p.product_id, p.product_name, month;

CREATE VIEW v_client_sales AS
SELECT c.business_id, c.client_id, c.full_name AS client, c.company_name, to_char(o.order_date, 'YYYY-MM') AS month,
       COUNT(*) AS orders, SUM(o.total_amount) AS revenue, MAX(o.order_date) AS last_order
FROM orders o
JOIN clients c ON c.client_id = o.client_id
WHERE o.status <> 'Cancelled'
GROUP BY c.business_id, c.client_id, c.full_name, c.company_name, month;

-- ---------- sample data (the same as connecta_crm.sql) ----------
INSERT INTO businesses (business_id, name, created_at) VALUES
 (1, 'Connecta Wholesale', '2026-09-01 09:00'),
 (2, 'Aida Print House',   '2026-11-15 09:00');

INSERT INTO users (user_id, full_name, email, role, password_hash, email_confirmed_at) VALUES
 (1, 'Aida Owner',     'owner@example.kz',   'Admin',
  'scrypt:32768:8:1$pDFqFMj6xRDq4SLy$4d9a61f2954c6e2b21c41a70c7152b21b2173498adb774be1fae2c9df04e1fb267c44556611e40bfbf2cd1f5302931084951beffdb452eaccc1c51118279807c', '2026-09-01 09:00'),
 (2, 'Dana Manager',   'dana@example.kz',    'Manager',
  'scrypt:32768:8:1$HxoYIFJGayZpcCVu$1396c137e231f783048be5c867ac871a373f33d23a7dfe0eb8cbec721466a5474da67a8c3f7d6e02b3ed9bce74b83e9a1c3a8e1b0008d26cbd3213ce0877b844', '2026-09-01 09:00'),
 (3, 'Timur Manager',  'timur@example.kz',   'Manager',
  'scrypt:32768:8:1$zLBkqb5ZhyI8tE68$91ca70b0b2c1924f9374360cd21c87e38108baab82d565dc5058a8103c7b7ee3ad8e11275f330abc720ccdcce8a0a5f8836fa8c166e12f6289f9aacda79341f3', '2026-09-01 09:00'),
 (4, 'Erlan Storekeeper', 'store@example.kz', 'Warehouse',
  'scrypt:32768:8:1$7URLZGOzV5AIYE2W$0cfcbbb5078f02c5b6fb66364fae290405d548b5a2d4c696aed9a9e747899a04b55e906a960ad205a55311f57cd808d5f8090ca70d99f3691d370bbfaa1cff43', '2026-09-01 09:00');

UPDATE users SET phone = '+77010000100' WHERE user_id = 1;   -- the owner logs in with the e-mail OR the phone

INSERT INTO business_members (business_id, user_id, role) VALUES
 (1, 1, 'Admin'), (1, 2, 'Manager'), (1, 3, 'Manager'), (1, 4, 'Warehouse'),
 (2, 1, 'Admin'), (2, 3, 'Manager');
-- Aida Print House starts empty on purpose (the demo fills it live), like connecta_crm.sql

INSERT INTO clients (client_id, full_name, phone, company_name, assigned_user_id, created_at, password_hash, email, email_confirmed_at) VALUES
 (101, 'Aru Flowers',       '+77010000001', 'Aru Flowers LLP',  2, '2026-09-01',
  'scrypt:32768:8:1$SD7rn0n3Vx9kB2rj$fd41e74ab185433f6e32369ac9aad9a7516cc1431a8a7e895be051ec6b4fb73a611742e4052a025d8b6ede399009074b22f8ac30791de3a46da6962005f7bffb',
  'aru@example.kz', '2026-09-01 09:00'),
 (102, 'Nurlan Auto',       '+77010000002', 'Nurlan Auto Service', 2, '2026-09-05',
  'scrypt:32768:8:1$Ym9443mtOZCQC5BX$ffbc72c6f8d1fc698b2ee3e958719c945dbf76b829d30f9533d619c828a681851bddf622355e03499b799df29e4d13f69b4cd806bd8c19332fdab22d6c7e33a3',
  'nurlan@example.kz', '2026-09-05 09:00'),
 (103, 'Sunny Cafe',        '+77010000003', 'Sunny Cafe',       3, '2026-09-10',
  'scrypt:32768:8:1$zvzKc5uOyXiuImLi$c0888d243e07046c2cee55dbe6bc7b7b054c85ef48232561804747bd9b5e4309d53760c953050d47706e43d23983dca4cd645b2665415590bff5123846361fa6',
  'sunny@example.kz', '2026-09-10 09:00'),
 (104, 'Green Market',      '+77010000004', NULL,               3, '2026-09-20',
  NULL, NULL, NULL);

-- BIN of the three companies (12 digits, the last one is the check digit: see the CHECK rule clients_bin_check)
UPDATE clients SET bin = '180340012346' WHERE client_id = 101;
UPDATE clients SET bin = '151140025675' WHERE client_id = 102;
UPDATE clients SET bin = '200640038911' WHERE client_id = 103;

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

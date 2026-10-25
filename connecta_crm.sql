-- Connecta CRM - database for Task 9 (CRM for Small Business)
-- Main action: a sales manager creates a new order for a client.
-- All data below is fictional.

CREATE TABLE users (
    user_id      INTEGER PRIMARY KEY,
    full_name    VARCHAR(100) NOT NULL,
    email        VARCHAR(100) NOT NULL UNIQUE,
    role         VARCHAR(20)  NOT NULL CHECK (role IN ('Admin', 'Manager', 'User'))
);

CREATE TABLE clients (
    client_id         INTEGER PRIMARY KEY,
    full_name         VARCHAR(100) NOT NULL,
    phone             VARCHAR(12)  NOT NULL UNIQUE,
    company_name      VARCHAR(100),
    assigned_user_id  INTEGER      NOT NULL,
    created_at        DATE         NOT NULL,
    FOREIGN KEY (assigned_user_id) REFERENCES users(user_id)
);

CREATE TABLE products (
    product_id      INTEGER PRIMARY KEY,
    product_name    VARCHAR(100)  NOT NULL,
    price           DECIMAL(10,2) NOT NULL CHECK (price > 0),
    stock_quantity  INTEGER       NOT NULL CHECK (stock_quantity >= 0)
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
    FOREIGN KEY (client_id) REFERENCES clients(client_id),
    FOREIGN KEY (user_id)   REFERENCES users(user_id)
);

CREATE TABLE order_items (
    order_item_id  INTEGER PRIMARY KEY,
    order_id       INTEGER       NOT NULL,
    product_id     INTEGER       NOT NULL,
    quantity       INTEGER       NOT NULL CHECK (quantity > 0),
    unit_price     DECIMAL(10,2) NOT NULL CHECK (unit_price > 0),
    FOREIGN KEY (order_id)   REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE TABLE tasks (
    task_id    INTEGER PRIMARY KEY,
    client_id  INTEGER      NOT NULL,
    user_id    INTEGER      NOT NULL,
    title      VARCHAR(150) NOT NULL,
    due_time   TIMESTAMP    NOT NULL,
    status     VARCHAR(20)  NOT NULL CHECK (status IN ('Open', 'Done', 'Overdue')),
    FOREIGN KEY (client_id) REFERENCES clients(client_id),
    FOREIGN KEY (user_id)   REFERENCES users(user_id)
);

-- Sample data
INSERT INTO users VALUES
 (1, 'Aida Owner',     'owner@example.kz',   'Admin'),
 (2, 'Dana Manager',   'dana@example.kz',    'Manager'),
 (3, 'Timur Manager',  'timur@example.kz',   'Manager');

INSERT INTO clients VALUES
 (101, 'Aru Flowers',       '+77010000001', 'Aru Flowers LLP',  2, '2026-09-01'),
 (102, 'Nurlan Auto',       '+77010000002', 'Nurlan Auto Service', 2, '2026-09-05'),
 (103, 'Sunny Cafe',        '+77010000003', 'Sunny Cafe',       3, '2026-09-10'),
 (104, 'Green Market',      '+77010000004', NULL,               3, '2026-09-20');

INSERT INTO products VALUES
 (1, 'Roses (pack of 25)',   12500, 40),
 (2, 'Gift box',              3000, 8),
 (3, 'Car oil 5L',           18000, 15),
 (4, 'Coffee beans 1kg',      9500, 25);

INSERT INTO orders VALUES
 (5001, 101, 2, '2026-10-12', '2026-10-14', 'Delivered', 28000),
 (5002, 102, 2, '2026-10-15', '2026-10-17', 'Paid',      126000),
 (5003, 103, 3, '2026-10-20', '2026-10-21', 'New',       19000),
 (5004, 101, 2, '2026-10-22', '2026-10-24', 'New',       37500);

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
-- COMMIT;   -- if any step fails: ROLLBACK;

# Aim and objectives

## Problem and users

Small wholesale companies in Kazakhstan (5–20 people) often keep clients in a notebook, orders in Excel and tasks
in WhatsApp. Information gets lost, two managers call the same client, and the owner cannot quickly see sales or
what is left in the warehouse. Big CRM systems are too complex and too expensive for such a small company.

**Users:** the owner of the business, sales managers, the warehouse worker and the clients of the company.

## Aim

To build a simple web CRM where a small business keeps its clients, products, orders and tasks in one database,
so a manager can create an order for a client in less than a minute.

## Objectives

Each objective can be checked on the working site or in the tests.

1. A manager can create an order with several products; the order is saved in one transaction and the stock goes down
   (check: page **New order**, tests in `tests/test_app.py`).
2. Every role sees only its pages: owner (admin), manager, warehouse worker, client
   (check: log in with each demo account, tests in `tests/test_access.py`).
3. The database itself keeps the data correct: CHECK, UNIQUE, FOREIGN KEY rules and triggers stop bad data
   (check: page **DB check** and `tests/test_app.py::test_database_rejects_bad_rows`, 16 tables and 22 triggers in `seed/connecta_crm.sql`).
4. A manager can search clients, tasks and products (by name, phone or barcode) and the owner can see a sales report
   (check: pages **Clients**, **Tasks**, **Warehouse**, **Reports**).
5. The system works on the internet and sends real e-mails (sign-up confirmation, password reset, order news)
   (check: https://connectacrm.pythonanywhere.com and `tests/test_mail.py`).

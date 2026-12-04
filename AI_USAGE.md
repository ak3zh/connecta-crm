# AI usage

We write here honestly which AI tools we used, for what, and what we checked or changed ourselves.
Every member adds his own part from his own GitHub account.

## ak3zh

| AI tool | Used for | What I checked or changed |
|---|---|---|
| Claude Code (Anthropic) | Round 8: database 2.9 (several businesses), joining the parts of the team, new tests | Ran all tests together (216 pass on SQLite, also run on PostgreSQL), opened every new page in the browser, fixed the cases where tests passed alone but failed together (the request counter of the ban was shared between tests) |
| Claude Code (Anthropic) | Real e-mails through Gmail: settings and a step-by-step check command | The first sends failed; the check showed the problem was the normal Gmail password, so I created an app password myself. I never gave the password to the AI. Then a real e-mail was sent and received |
| Claude Code (Anthropic) | Free hosting on PythonAnywhere: `wsgi.py`, secret key from `.env`, safe cookies, deploy steps | Opened the working site, checked that the styles load and the error log is empty. The secret key was made on the server and never shown; the Gmail password on the server is entered by me, not by the AI |
| Claude Code (Anthropic) | Project documents and diagrams (`docs/`), first drafts of the reports | Checked every number against the code and GitHub (tables, triggers, tests, commits); changed the texts where they did not match what we really did |
| Claude Code (Anthropic) | Three languages EN / RU / KZ (`src/features/i18n.py`, 12 tests in `tests/test_i18n.py`) | Opened the translated pages in Russian and Kazakh in the browser, also on a phone size. The first version could show a client name inside a translated text as HTML; it was changed so the name is always plain text (test `test_values_in_a_text_are_escaped`). The switch made the header two lines on a 1280 px screen, so it became one small button `EN ▾`. The Kazakh texts are not yet checked by a native speaker |
| Claude Code (Anthropic) | Moving the code to `src/` and the demo data to `seed/`; uploading the round 8 files of diasovpn2 (he is co-author of those commits) | Compared every file with the project before the upload, ran all 228 tests and `bash run.sh` on a clean copy. Ran the tests on PostgreSQL too: 224 pass, 2 skipped (SQLite only), 2 old tests fail because they check things that exist only in SQLite |

## Vilencea

| AI tool | Used for | What I checked or changed |
|---|---|---|
| Claude, ChatGPT | DB check page (`src/features/check.py`): the rules of every column, delete protection for clients, the rights table | Wrote 11 tests in `tests/test_check.py`: every kind of bad data is rejected by the database, an archived client or employee cannot log in until restored, the last administrator cannot be removed. 2 of them check SQLite-only things (GLOB, trigger syntax) and fail on PostgreSQL – to be marked as SQLite only |
| Claude, ChatGPT | Soft delete and restore of clients, account archive, login required on every page, the audit page with sections, filters and sorting | Wrote tests in `tests/test_access.py` (a guest must log in, a manager cannot manage accounts, audit filters and sorting); if writing to the audit log fails, the account change is rolled back (test in `tests/test_check.py`) |
| Claude, ChatGPT | Several businesses in one account (`src/features/business.py`) | Wrote 13 tests in `tests/test_business.py`: lists show only the chosen business, the role is the role in that business, you cannot switch to a business where you do not work, the database keeps businesses apart |

## diasovpn2

| AI tool | Used for | What I checked or changed |
|---|---|---|
| Claude, ChatGPT | Access by roles, ban for too many requests, lock after 5 wrong passwords (`src/features/access.py`, `src/features/security.py`) | Wrote 11 tests in `tests/test_security.py`: 5 wrong passwords lock the login, the warning shows how many tries are left, the lock ends after 5 minutes, the admin can unlock; the ban is tested in `tests/test_access.py` |
| Claude, ChatGPT | Client cabinet: my orders, totals, ask for a call, cancel only his own new order | Wrote 4 tests in `tests/test_client.py`: a client sees only his orders and can cancel only his own new order |
| Claude, ChatGPT | Round 8: PostgreSQL, accounts by e-mail (sign up, confirm, invite), backups, real e-mails through Gmail (uploaded by ak3zh, I am co-author) | Tests `tests/test_accounts.py` (the password is saved only as a hash, the e-mail must be confirmed, the answer is the same for unknown e-mails) and `tests/test_backup.py` (a broken backup changes nothing, only the admin can restore). The Gmail app password was never given to the AI |

## Danil943947

| AI tool | Used for | What I checked or changed |
|---|---|---|
| Claude, ChatGPT | Warehouse: employee registration with a password hash, new products, deliveries, search by barcode (scanner / camera / typed) | Wrote 13 tests in `tests/test_warehouse.py` and 3 in `tests/test_products.py`: only a hash is saved, a price of 0 or less and an empty name are rejected, a delivery adds to the old stock, an unknown barcode goes into the new product form, the database itself demands a barcode |
| Claude, ChatGPT | Password reset by e-mail and password change (`src/features/password_reset.py`) | Wrote 16 tests in `tests/test_password_reset.py` and 5 in `tests/test_password_change.py`: the link works only 30 minutes, a newer link replaces the older one, an unknown e-mail gets the same answer, the link is not written into the audit log, a bad new password changes nothing |

## Aslanz200

| AI tool | Used for | What I checked or changed |
|---|---|---|
| Claude, ChatGPT | Login of staff and clients with password hashes (`src/features/login.py`) | Wrote 4 tests in `tests/test_login.py`: staff log in and out, a client logs in by phone, a wrong password is refused, only hashes are stored in the database |
| Claude, ChatGPT | Order history, repeat an order (`src/features/reorder.py`), invoice as Word and text (`src/features/invoice.py`) | Wrote 11 tests in `tests/test_reorder.py` (the repeat is saved in one transaction, not enough stock saves nothing, a client cannot repeat another client's order) and 9 in `tests/test_invoice.py` (the Word file is a real .docx, special characters do not break it, the total is the same as in the database, a client downloads only his own invoice) |

## AssylbekZhumash

| AI tool | Used for | What I checked or changed |
|---|---|---|
| Claude, ChatGPT | Tasks (`src/features/tasks.py`): new task, complete and reopen, search, filters, the order of tasks (a task waits for the previous one) | Wrote 22 tests in `tests/test_tasks.py`: a task without a title or client is rejected, bad filter values are ignored, the filter stays after an action, a circle of tasks is rejected by the database, a task and its link are saved together |
| Claude, ChatGPT | Add a client with a duplicate warning, the client list and the client card, the user flow between pages (`src/features/flow.py`) | Wrote 10 tests in `tests/test_flow.py`: client search, the card shows everything and the next steps, a new order opens with the client chosen, a client of another business gives 404; duplicate warning and bad phone format are tested in `tests/test_tasks.py` |

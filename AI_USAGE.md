# AI usage

We write here honestly which AI tools we used, for what, and what we checked or changed ourselves.
Every member adds his own part from his own GitHub account.

## ak3zh

| AI tool | Used for | What I did myself |
|---|---|---|
| Claude Code (Anthropic) | Reviewing code from my task descriptions: database (several businesses in one account), the Flask base, orders | I planned the database design and set every task; I joined the parts of all members and checked them together before every upload; I found tests that passed alone but failed together and had them fixed |
| Claude Code (Anthropic) | Three languages EN / RU / KZ | I chose which pages to translate; I tested them in the browser in Russian, Kazakh and on a phone size; I found that the header broke into two lines and that a client name could show as HTML, and had both fixed |
| Claude Code (Anthropic) | Step-by-step instructions for Gmail and hosting on PythonAnywhere | I created the Gmail app password, entered the passwords on the server and changed the demo passwords on the live site myself; passwords were never given to the AI; I updated the live site and hid the demo password hint there |
| Claude Code (Anthropic) | Drafts of `docs/`, diagrams and reports; moving the code to `src/` and the demo data to `seed/` | I decided the folder structure; I checked every number against the code and GitHub and corrected texts that did not match our work; I ran all tests |

## Vilencea

_To be added by the member from his own GitHub account: AI tool, what it was used for, what was checked or changed._

## diasovpn2

_To be added by the member from his own GitHub account: AI tool, what it was used for, what was checked or changed._

## Danil943947

| AI tool | Used for | What I checked or changed |
|---|---|---|
| ChatGPT | Warehouse: products, deliveries, search by barcode | A delivery adds to the old stock; an unknown barcode opens the new product form; a price of 0 or less is rejected (`tests/test_warehouse.py`, `tests/test_products.py`) |
| ChatGPT | Password reset and change by e-mail | The link works only 30 minutes; a newer link replaces the older one; a bad new password changes nothing (`tests/test_password_reset.py`, `tests/test_password_change.py`) |

## Aslanz200

_To be added by the member from his own GitHub account: AI tool, what it was used for, what was checked or changed._

## AssylbekZhumash

_To be added by the member from his own GitHub account: AI tool, what it was used for, what was checked or changed._

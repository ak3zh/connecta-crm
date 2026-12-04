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

## Vilencea

_To be added by the member: AI tool, what it was used for, what was checked or changed._

## diasovpn2

_To be added by the member._

## Danil943947

_To be added by the member._

## Aslanz200

_To be added by the member._

## AssylbekZhumash

_To be added by the member._

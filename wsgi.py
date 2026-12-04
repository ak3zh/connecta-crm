"""Entry point for a web server (PythonAnywhere, gunicorn ...): it imports `application`.
Locally nothing changes: bash run.sh / run.bat start app.py as before.
The code is in src/; the settings (SECRET_KEY, SMTP_..., SITE_URL) come from the file .env next to this file (db.load_env)."""
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import db  # noqa: E402  – reads .env

db.ensure_db()                     # first start on the server: builds connecta.db from seed/connecta_crm.sql
from app import app as application  # noqa: E402,F401

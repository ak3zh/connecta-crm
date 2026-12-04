#!/bin/bash
# Start Connecta CRM: ./run.sh  ->  http://127.0.0.1:5000
set -e
cd "$(dirname "$0")"

# 1. Create the virtual environment once
if [ ! -d .venv ]; then
  echo "Creating .venv ..."
  python3 -m venv .venv
fi

# 2. Install Flask only if it is missing (so the app also starts offline)
if ! .venv/bin/python -c "import flask" 2>/dev/null; then
  echo "Installing Flask ..."
  .venv/bin/pip install -r requirements.txt
fi

# 2b. PostgreSQL driver – only needed when .env has DATABASE_URL (the cloud database)
if grep -qs "^DATABASE_URL=" .env && ! .venv/bin/python -c "import psycopg" 2>/dev/null; then
  echo "Installing the PostgreSQL driver ..."
  .venv/bin/pip install "psycopg[binary]"
fi

# 3. Build connecta.db from seed/connecta_crm.sql if it does not exist (the code is in src/)
if [ ! -f connecta.db ]; then
  echo "Creating connecta.db from seed/connecta_crm.sql ..."
  .venv/bin/python -c "import sys; sys.path.insert(0, 'src'); import db; db.reset_db()"
fi

# 4. Start the app
echo "Open http://127.0.0.1:5000   (stop with Ctrl+C)"
.venv/bin/python src/app.py

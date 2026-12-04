@echo off
rem Start Connecta CRM on Windows: double-click this file -> open http://127.0.0.1:5000
cd /d "%~dp0"

rem 0. Python must be installed (python.org, tick "Add Python to PATH")
where python >nul 2>nul || (echo Python not found. Install it from https://www.python.org and tick "Add Python to PATH". & pause & exit /b)

rem 1. Create the virtual environment once
if not exist .venv (
  echo Creating .venv ...
  python -m venv .venv
)

rem 2. Install Flask only if it is missing
.venv\Scripts\python -c "import flask" 2>nul || .venv\Scripts\pip install -r requirements.txt

rem 2b. PostgreSQL driver - only when .env has DATABASE_URL (the cloud database)
findstr /b "DATABASE_URL=" .env >nul 2>nul && (.venv\Scripts\python -c "import psycopg" 2>nul || .venv\Scripts\pip install "psycopg[binary]")

rem 3. Build connecta.db from seed\connecta_crm.sql if it does not exist (the code is in src\)
if not exist connecta.db .venv\Scripts\python -c "import sys; sys.path.insert(0, 'src'); import db; db.reset_db()"

rem 4. Start the app
echo Open http://127.0.0.1:5000   (stop with Ctrl+C)
.venv\Scripts\python src\app.py
pause

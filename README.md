# Connecta CRM – local demo (BIS Task 9) – work in progress

1. Mac: open Terminal in this folder and run `bash run.sh`. Windows: double-click `run.bat`.
   The first run needs internet once to install Flask. See HOW_TO_RUN.txt.
2. Open http://127.0.0.1:5000 in the browser (not `localhost:5000` – on a Mac that is AirPlay).
3. Stop with `Ctrl+C`. Checks: `.venv/bin/pip install pytest && .venv/bin/python -m pytest -q`

## Demo order for the presentation
Home → New order (create an order live) → Orders (open it) → Tables → Database (ERD) →
SQL → Rule tests (run all) → Next steps → Reset demo data.

EXPENDUR - simplified source baseline

Copy the source files into the existing project, preserving .env, credentials,
venv and uploads. Back up your current files first. Run python app.py from the
activated virtual environment. Hard refresh the browser.

This package combines the uploaded source and Step 1 navigation/form update.
Selected Python loops and JavaScript helpers were simplified, compact Python
statements expanded where syntax trees remain equivalent, and Python file
purpose comments added. Existing API paths and database fields are retained.
Not every advanced construct or dense HTML/JS expression has been rewritten.
Security checks, transactions and exception handling are intentionally retained.

Start reading app.py, then config.py, firebase_config.py, auth_service.py,
security.py, organization_service.py, expense_service.py, receipt_service.py,
ocr_service.py. templates/base.html is the shared layout. The five dashboard
HTML files contain role-specific sections. static/style.css styles the pages;
main.js contains shared helpers, data.js demo data, admin-live.js and
employee-live.js connect the two live dashboards to Flask.

Manager, finance and auditor are still demo interfaces. Employee OCR is disabled;
manager OCR, dynamic AI extraction, ML and feedback training are not implemented.
Do not use demo decisions as real approvals. No database migration is required.

Checks: all Python files compile, all five JS files pass node --check, all eight
Jinja templates parse, and a synthetic OCR row reconstruction test passes.
Live Firebase, actual OCR inference and browser layout were not tested here.

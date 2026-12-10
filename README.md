# Personal Finance Tracker

A Python Flask web application for recording income and expenses, organizing transactions, and reviewing monthly spending.

## Features

- Account registration, login, and logout
- Password hashing with Werkzeug
- Add, edit, view, and delete income and expense transactions
- Categories for income and expenses
- Filter transactions by type, category, and date range
- Dashboard totals for current-month income, expenses, and balance
- Category-wise expense pie chart and six-month spending trend
- SQLite persistence and per-user transaction ownership
- Responsive Bootstrap interface and server-side validation

## Technology

Python, Flask, Flask-SQLAlchemy, Flask-Login, SQLite, HTML, CSS, Bootstrap 5, JavaScript, and Chart.js.

## Run locally

1. Install Python 3.10 or later.
2. Open a terminal in this project folder.
3. Create and activate a virtual environment:

   macOS/Linux:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   Windows:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
6. Start the application:
   ```bash
   python app.py
   ```
7. Open http://127.0.0.1:5000 in your browser and register an account.

The SQLite database is created automatically on first run.

## Project structure

```text
personal_finance_tracker/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── transactions.html
│   ├── transaction_form.html
│   └── 404.html
└── static/
    └── css/
        └── style.css
```

## Notes

- All transaction queries are scoped to the logged-in user.
- Passwords are stored as hashes, never as plain text.
- Amounts must be positive and are stored to two decimal places.
- Before deployment, set a strong secret key, turn off debug mode, and configure a production database. The included Gunicorn dependency can serve the app in production.
- Bootstrap and Chart.js are loaded from their public CDNs, so the browser needs internet access for those assets.

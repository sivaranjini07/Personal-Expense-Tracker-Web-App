import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Flask, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///finance_tracker.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "info"

EXPENSE_CATEGORIES = ["Food", "Travel", "Shopping", "Bills", "Entertainment", "Education", "Health", "Other"]
INCOME_CATEGORIES = ["Salary", "Allowance", "Freelance", "Investment", "Gift", "Other"]
CATEGORIES = sorted(set(EXPENSE_CATEGORIES + INCOME_CATEGORIES))


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    transactions = db.relationship("Transaction", backref="owner", lazy=True, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    kind = db.Column(db.String(10), nullable=False)  # income or expense
    category = db.Column(db.String(40), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False, default=date.today)
    notes = db.Column(db.String(500))
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def parse_transaction_form():
    title = request.form.get("title", "").strip()
    kind = request.form.get("kind", "").strip().lower()
    category = request.form.get("category", "").strip()
    notes = request.form.get("notes", "").strip()
    raw_amount = request.form.get("amount", "").strip()
    raw_date = request.form.get("transaction_date", "").strip()

    if not title or len(title) > 120:
        raise ValueError("Enter a title (maximum 120 characters).")
    if kind not in ("income", "expense"):
        raise ValueError("Choose either income or expense.")
    allowed = INCOME_CATEGORIES if kind == "income" else EXPENSE_CATEGORIES
    if category not in allowed:
        raise ValueError("Choose a valid category for this transaction type.")
    try:
        amount = Decimal(raw_amount)
        if not amount.is_finite() or amount <= 0 or amount > Decimal("9999999999.99"):
            raise ValueError
        amount = amount.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("Enter a valid amount greater than zero.")
    try:
        transaction_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Choose a valid transaction date.")
    if len(notes) > 500:
        raise ValueError("Notes must be 500 characters or fewer.")
    return title, amount, kind, category, transaction_date, notes


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not username or len(username) > 80:
            flash("Enter a username (maximum 80 characters).", "danger")
        elif not email or len(email) > 120 or "@" not in email:
            flash("Enter a valid email address.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif User.query.filter((User.username == username) | (User.email == email)).first():
            flash("That username or email is already registered.", "danger")
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Account created successfully. Welcome!", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash("You are now logged in.", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    today = date.today()
    month_start = today.replace(day=1)
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(
        Transaction.transaction_date.desc(), Transaction.id.desc()
    ).limit(8).all()

    all_month = Transaction.query.filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_date >= month_start,
        Transaction.transaction_date <= today
    ).all()
    total_income = sum((t.amount for t in all_month if t.kind == "income"), Decimal("0.00"))
    total_expenses = sum((t.amount for t in all_month if t.kind == "expense"), Decimal("0.00"))
    balance = total_income - total_expenses

    category_totals = {}
    for t in all_month:
        if t.kind == "expense":
            category_totals[t.category] = category_totals.get(t.category, Decimal("0.00")) + t.amount

    monthly_labels, monthly_values = [], []
    for offset in range(5, -1, -1):
        month_index = today.month - 1 - offset
        year = today.year + month_index // 12
        month = month_index % 12 + 1
        start = date(year, month, 1)
        end = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
        rows = Transaction.query.filter(
            Transaction.user_id == current_user.id,
            Transaction.kind == "expense",
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end
        ).all()
        monthly_labels.append(start.strftime("%b %Y"))
        monthly_values.append(float(sum((r.amount for r in rows), Decimal("0.00"))))

    return render_template(
        "dashboard.html", transactions=transactions,
        total_income=total_income, total_expenses=total_expenses, balance=balance,
        category_labels=list(category_totals.keys()),
        category_values=[float(v) for v in category_totals.values()],
        monthly_labels=monthly_labels, monthly_values=monthly_values,
        today=today
    )


@app.route("/transactions")
@login_required
def transactions():
    query = Transaction.query.filter_by(user_id=current_user.id)
    kind = request.args.get("kind", "")
    category = request.args.get("category", "")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    if kind in ("income", "expense"):
        query = query.filter_by(kind=kind)
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    try:
        if start_date:
            query = query.filter(Transaction.transaction_date >= datetime.strptime(start_date, "%Y-%m-%d").date())
        if end_date:
            query = query.filter(Transaction.transaction_date <= datetime.strptime(end_date, "%Y-%m-%d").date())
    except ValueError:
        flash("Invalid date filter. Please select valid dates.", "warning")
    rows = query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).all()
    return render_template("transactions.html", transactions=rows, categories=CATEGORIES,
                           selected_kind=kind, selected_category=category,
                           start_date=start_date, end_date=end_date)


@app.route("/transactions/add", methods=["GET", "POST"])
@login_required
def add_transaction():
    if request.method == "POST":
        try:
            values = parse_transaction_form()
            transaction = Transaction(
                title=values[0], amount=values[1], kind=values[2], category=values[3],
                transaction_date=values[4], notes=values[5], user_id=current_user.id
            )
            db.session.add(transaction)
            db.session.commit()
            flash("Transaction added successfully.", "success")
            return redirect(url_for("transactions"))
        except ValueError as error:
            flash(str(error), "danger")
    return render_template("transaction_form.html", mode="Add", transaction=None,
                           income_categories=INCOME_CATEGORIES, expense_categories=EXPENSE_CATEGORIES,
                           today=date.today().isoformat())


@app.route("/transactions/<int:transaction_id>/edit", methods=["GET", "POST"])
@login_required
def edit_transaction(transaction_id):
    transaction = Transaction.query.filter_by(id=transaction_id, user_id=current_user.id).first_or_404()
    if request.method == "POST":
        try:
            values = parse_transaction_form()
            transaction.title, transaction.amount, transaction.kind = values[0], values[1], values[2]
            transaction.category, transaction.transaction_date, transaction.notes = values[3], values[4], values[5]
            db.session.commit()
            flash("Transaction updated successfully.", "success")
            return redirect(url_for("transactions"))
        except ValueError as error:
            flash(str(error), "danger")
    return render_template("transaction_form.html", mode="Edit", transaction=transaction,
                           income_categories=INCOME_CATEGORIES, expense_categories=EXPENSE_CATEGORIES,
                           today=date.today().isoformat())


@app.route("/transactions/<int:transaction_id>/delete", methods=["POST"])
@login_required
def delete_transaction(transaction_id):
    transaction = Transaction.query.filter_by(id=transaction_id, user_id=current_user.id).first_or_404()
    db.session.delete(transaction)
    db.session.commit()
    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions"))


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "true").lower() == "true")

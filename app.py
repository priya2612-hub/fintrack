import csv
import io
from calendar import monthrange
from datetime import date, datetime

from flask import (Flask, Response, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import (LoginManager, current_user, login_required,
                         login_user, logout_user)
from sqlalchemy import func

from models import Budget, Expense, User, db

CATEGORIES = ["Food", "Rent", "Travel", "Shopping", "Bills", "Other"]

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-to-any-random-text"
app.config["SQLALCHEMY_DATABASE_URI"] = "mysql+pymysql://fintrack_user:Fintrack123@localhost:3306/fintrack"
db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith("/api/"):
        return jsonify(error="Please log in again"), 401
    return redirect(url_for("login"))


# ---------- helpers ----------
def month_range(month_str):
    """'2026-10' -> (date(2026,10,1), date(2026,11,1))"""
    y, m = map(int, month_str.split("-"))
    start = date(y, m, 1)
    end = date(y + 1, 1, 1) if m == 12 else date(y, m + 1, 1)
    return start, end


def shift_month(month_str, delta):
    y, m = map(int, month_str.split("-"))
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12}-{idx % 12 + 1:02d}"


def get_month_arg():
    value = request.args.get("month") or date.today().strftime("%Y-%m")
    try:
        month_range(value)
    except ValueError:
        value = date.today().strftime("%Y-%m")
    return value


def user_expenses(month_str):
    start, end = month_range(month_str)
    return Expense.query.filter(
        Expense.user_id == current_user.id,
        Expense.date >= start,
        Expense.date < end,
    )


def parse_expense(data):
    """Validate JSON body. Returns (clean_dict, error_message)."""
    try:
        amount = float(data.get("amount"))
    except (TypeError, ValueError):
        return None, "Amount must be a number"
    if amount <= 0:
        return None, "Amount must be greater than 0"
    category = data.get("category")
    if category not in CATEGORIES:
        return None, "Invalid category"
    try:
        d = date.fromisoformat(data.get("date", ""))
    except ValueError:
        return None, "Invalid date"
    note = (data.get("note") or "").strip()[:100]
    return {"amount": amount, "category": category, "date": d, "note": note}, None


# ---------- pages ----------
@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(password) < 6:
            flash("Username needs 3+ characters and password 6+ characters")
        elif User.query.filter_by(username=username).first():
            flash("That username is already taken")
        else:
            user = User(username=username)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            return redirect(url_for("dashboard"))
    return render_template("login.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(request.form.get("password", "")):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Wrong username or password")
    return render_template("login.html", mode="login")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", username=current_user.username,
                           categories=CATEGORIES)


@app.route("/export.csv")
@login_required
def export_csv():
    rows = (Expense.query.filter_by(user_id=current_user.id)
            .order_by(Expense.date.desc()).all())
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Date", "Category", "Note", "Amount"])
    for r in rows:
        writer.writerow([r.date.isoformat(), r.category, r.note or "", r.amount])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=expenses.csv"})


# ---------- API ----------
@app.route("/api/expenses", methods=["GET", "POST"])
@login_required
def api_expenses():
    if request.method == "GET":
        month = get_month_arg()
        rows = user_expenses(month).order_by(Expense.date.desc(), Expense.id.desc()).all()
        return jsonify([r.to_dict() for r in rows])

    clean, error = parse_expense(request.get_json(silent=True) or {})
    if error:
        return jsonify(error=error), 400
    expense = Expense(user_id=current_user.id, **clean)
    db.session.add(expense)
    db.session.commit()
    return jsonify(expense.to_dict()), 201


@app.route("/api/expenses/<int:expense_id>", methods=["PUT", "DELETE"])
@login_required
def api_expense_one(expense_id):
    expense = Expense.query.filter_by(id=expense_id, user_id=current_user.id).first()
    if not expense:
        return jsonify(error="Expense not found"), 404

    if request.method == "DELETE":
        db.session.delete(expense)
        db.session.commit()
        return jsonify(ok=True)

    clean, error = parse_expense(request.get_json(silent=True) or {})
    if error:
        return jsonify(error=error), 400
    for key, value in clean.items():
        setattr(expense, key, value)
    db.session.commit()
    return jsonify(expense.to_dict())


@app.route("/api/summary")
@login_required
def api_summary():
    month = get_month_arg()
    start, end = month_range(month)
    days_in_month = monthrange(start.year, start.month)[1]
    today = date.today()

    q = user_expenses(month)
    total = q.with_entities(func.coalesce(func.sum(Expense.amount), 0)).scalar()
    count = q.count()
    highest = q.with_entities(func.coalesce(func.max(Expense.amount), 0)).scalar()

    # days elapsed: whole month for past months, up to today for this month
    if start.strftime("%Y-%m") == today.strftime("%Y-%m"):
        days_elapsed = max(today.day, 1)
    else:
        days_elapsed = days_in_month
    per_day = total / days_elapsed if days_elapsed else 0
    forecast = max(total, per_day * days_in_month)

    by_category = {
        cat: amt for cat, amt in
        q.with_entities(Expense.category, func.sum(Expense.amount))
        .group_by(Expense.category).all()
    }

    # trend: last 6 months ending at the selected month
    trend = []
    for i in range(5, -1, -1):
        m = shift_month(month, -i)
        s, e = month_range(m)
        t = (db.session.query(func.coalesce(func.sum(Expense.amount), 0))
             .filter(Expense.user_id == current_user.id,
                     Expense.date >= s, Expense.date < e).scalar())
        trend.append({"month": m, "total": t})

    budget_row = Budget.query.filter_by(user_id=current_user.id, month=month).first()

    return jsonify(
        total=round(total, 2),
        per_day=round(per_day, 2),
        count=count,
        highest=round(highest, 2),
        forecast=round(forecast, 2),
        budget=budget_row.amount if budget_row else 0,
        by_category=by_category,
        trend=trend,
    )


@app.route("/api/budget", methods=["POST"])
@login_required
def api_budget():
    data = request.get_json(silent=True) or {}
    month = data.get("month", "")
    try:
        month_range(month)
        amount = float(data.get("amount"))
    except (ValueError, TypeError):
        return jsonify(error="Invalid month or amount"), 400
    if amount < 0:
        return jsonify(error="Amount cannot be negative"), 400

    row = Budget.query.filter_by(user_id=current_user.id, month=month).first()
    if amount == 0:
        if row:
            db.session.delete(row)
    elif row:
        row.amount = amount
    else:
        db.session.add(Budget(user_id=current_user.id, month=month, amount=amount))
    db.session.commit()
    return jsonify(ok=True)


with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True, ssl_context=("fintrack.test+2.pem", "fintrack.test+2-key.pem"))

import hmac
import os
import re
from functools import wraps
from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from mysql.connector import Error as MySQLError

from db import get_db_connection, load_env_file

# Load local environment variables from .env (if present) before configuring Flask.
load_env_file()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

FIELD_LIMITS = {
    "name": ("Student Name", 100),
    "roll_no": ("Roll Number", 20),
    "branch": ("Branch", 50),
    "email": ("Email Address", 100),
    "phone": ("Phone Number", 15),
}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^[0-9+\-\s()]{7,15}$")


def get_db():
    """Return a MySQL connection for the current request."""
    if "db" not in g:
        g.db = get_db_connection()
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    """Close the MySQL connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None and db.is_connected():
        db.close()


def validate_student_form(form):
    """Clean and validate student form inputs; return (data, error_message)."""
    data = {}
    for field, (label, max_length) in FIELD_LIMITS.items():
        value = form.get(field, "").strip()
        if not value:
            return None, f"{label} is required."
        if len(value) > max_length:
            return None, f"{label} must be at most {max_length} characters."
        data[field] = value

    if not EMAIL_PATTERN.match(data["email"]):
        return None, "Please enter a valid email address."

    digits_only = "".join(ch for ch in data["phone"] if ch.isdigit())
    if not PHONE_PATTERN.match(data["phone"]) or len(digits_only) < 7:
        return None, "Please enter a valid phone number (7 to 15 characters)."

    return data, None


def escape_like_pattern(keyword):
    """Escape LIKE wildcards so characters like % or _ are matched literally."""
    escaped = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return f"%{escaped}%"


def is_safe_next_url(target):
    """Allow only internal relative redirect paths to prevent open redirects."""
    return bool(target) and target.startswith("/") and not target.startswith("//")


def login_required(view_func):
    """Require an authenticated admin session for protected routes."""
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not session.get("is_admin"):
            if request.path != "/":
                flash("Please log in as admin to continue.", "error")
            next_url = request.full_path.rstrip("?") if request.method == "GET" else None
            if next_url and next_url != "/":
                return redirect(url_for("login", next=next_url))
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)
    return wrapped_view


@app.route("/login", methods=["GET", "POST"])
def login():
    """Render and process the admin login form."""
    if session.get("is_admin"):
        return redirect(url_for("home"))

    next_url = request.args.get("next", "") if request.method == "GET" else request.form.get("next", "")
    entered_username = ""

    if request.method == "POST":
        entered_username = request.form.get("username", "").strip()
        entered_password = request.form.get("password", "")

        expected_username = os.environ.get("ADMIN_USERNAME", "").strip()
        expected_password = os.environ.get("ADMIN_PASSWORD", "")

        if not expected_username or not expected_password:
            flash(
                "Admin login is not configured. Set ADMIN_USERNAME and ADMIN_PASSWORD in your environment.",
                "error",
            )
            return render_template("login.html", username=entered_username, next_url=next_url), 500

        username_ok = hmac.compare_digest(entered_username, expected_username)
        password_ok = hmac.compare_digest(entered_password, expected_password)

        if username_ok and password_ok:
            session.clear()
            session["is_admin"] = True
            session["admin_username"] = expected_username
            flash("Logged in successfully!", "success")
            if is_safe_next_url(next_url):
                return redirect(next_url)
            return redirect(url_for("home"))

        flash("Invalid admin username or password.", "error")

    return render_template("login.html", username=entered_username, next_url=next_url)


@app.route("/logout", methods=["POST"])
def logout():
    """Log out the current admin user."""
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def home():
    """Display all students on the dashboard."""
    students = []
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, name, roll_no, branch, email, phone FROM students ORDER BY id ASC"
            )
            students = cursor.fetchall()
        finally:
            cursor.close()
    except MySQLError as err:
        flash(f"Database connection error: {err.msg}", "error")

    return render_template(
        "index.html",
        students=students,
        total_count=len(students),
        keyword="",
        is_search=False,
    )


@app.route("/add", methods=["POST"])
@login_required
def add_student():
    """Validate and insert a new student record."""
    data, error = validate_student_form(request.form)
    if error:
        flash(error, "error")
        return redirect(url_for("home"))

    try:
        db = get_db()
        cursor = db.cursor()
        try:
            query = """
                INSERT INTO students (name, roll_no, branch, email, phone)
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(
                query,
                (
                    data["name"],
                    data["roll_no"],
                    data["branch"],
                    data["email"],
                    data["phone"],
                ),
            )
            db.commit()
            flash("Student added successfully!", "success")
        except MySQLError as err:
            db.rollback()
            flash(f"Could not add student: {err.msg}", "error")
        finally:
            cursor.close()
    except MySQLError as err:
        flash(f"Database connection error: {err.msg}", "error")

    return redirect(url_for("home"))


@app.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_student(id):
    """Display the edit form for a student or save updated details."""
    try:
        db = get_db()
    except MySQLError as err:
        flash(f"Database connection error: {err.msg}", "error")
        return redirect(url_for("home"))

    if request.method == "POST":
        data, error = validate_student_form(request.form)
        if error:
            flash(error, "error")
            student = {"id": id, **{k: request.form.get(k, "").strip() for k in FIELD_LIMITS}}
            return render_template("edit.html", student=student)

        cursor = db.cursor()
        try:
            query = """
                UPDATE students
                SET name = %s, roll_no = %s, branch = %s, email = %s, phone = %s
                WHERE id = %s
            """
            cursor.execute(
                query,
                (
                    data["name"],
                    data["roll_no"],
                    data["branch"],
                    data["email"],
                    data["phone"],
                    id,
                ),
            )
            if cursor.rowcount == 0:
                db.rollback()
                flash("Student not found.", "error")
                return redirect(url_for("home"))

            db.commit()
            flash("Student updated successfully!", "success")
            return redirect(url_for("home"))
        except MySQLError as err:
            db.rollback()
            flash(f"Could not update student: {err.msg}", "error")
            student = {"id": id, **data}
            return render_template("edit.html", student=student)
        finally:
            cursor.close()

    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, name, roll_no, branch, email, phone FROM students WHERE id = %s",
            (id,),
        )
        student = cursor.fetchone()
    except MySQLError as err:
        flash(f"Could not load student: {err.msg}", "error")
        return redirect(url_for("home"))
    finally:
        cursor.close()

    if student is None:
        flash("Student not found.", "error")
        return redirect(url_for("home"))

    return render_template("edit.html", student=student)


@app.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete_student(id):
    """Delete a student record by ID."""
    try:
        db = get_db()
        cursor = db.cursor()
        try:
            cursor.execute("DELETE FROM students WHERE id = %s", (id,))
            if cursor.rowcount == 0:
                db.rollback()
                flash("Student not found.", "error")
            else:
                db.commit()
                flash("Student deleted successfully!", "success")
        except MySQLError as err:
            db.rollback()
            flash(f"Could not delete student: {err.msg}", "error")
        finally:
            cursor.close()
    except MySQLError as err:
        flash(f"Database connection error: {err.msg}", "error")

    return redirect(url_for("home"))


@app.route("/search")
@login_required
def search_student():
    """Search students by name or roll number."""
    keyword = request.args.get("keyword", "").strip()
    if not keyword:
        return redirect(url_for("home"))

    students = []
    total_count = 0
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            pattern = escape_like_pattern(keyword)
            query = """
                SELECT id, name, roll_no, branch, email, phone
                FROM students
                WHERE name LIKE %s ESCAPE '!' OR roll_no LIKE %s ESCAPE '!'
                ORDER BY id ASC
            """
            cursor.execute(query, (pattern, pattern))
            students = cursor.fetchall()

            cursor.execute("SELECT COUNT(*) AS total FROM students")
            count_row = cursor.fetchone()
            total_count = count_row["total"] if count_row else len(students)
        finally:
            cursor.close()
    except MySQLError as err:
        flash(f"Search failed: {err.msg}", "error")

    return render_template(
        "index.html",
        students=students,
        total_count=total_count,
        keyword=keyword,
        is_search=True,
    )


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "False").lower() in ("1", "true", "yes")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=debug_mode)

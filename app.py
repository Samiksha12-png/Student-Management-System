
import os
import re
import uuid
from datetime import timedelta
from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from mysql.connector import Error as MySQLError

from db import get_db_connection, load_env_file

# Load local environment variables from .env (if present) before configuring Flask.
load_env_file()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")
app.permanent_session_lifetime = timedelta(days=365)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
default_secure_cookie = "True" if os.environ.get("RENDER", "").lower() == "true" else "False"
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("SESSION_COOKIE_SECURE", default_secure_cookie).lower() in ("1", "true", "yes")
)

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


def get_owner_id():
    """Return this browser's persistent unique owner ID, creating one if needed."""
    owner_id = session.get("owner_id")
    if not isinstance(owner_id, str) or len(owner_id) != 32:
        owner_id = uuid.uuid4().hex
        session["owner_id"] = owner_id
    session.permanent = True
    return owner_id


@app.route("/")
def home():
    """Display this browser's students on the dashboard."""
    owner_id = get_owner_id()
    students = []
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute(
                """
                SELECT id, name, roll_no, branch, email, phone
                FROM students
                WHERE owner_id = %s
                ORDER BY id ASC
                """,
                (owner_id,),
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
def add_student():
    """Validate and insert a new student record for this browser."""
    owner_id = get_owner_id()
    data, error = validate_student_form(request.form)
    if error:
        flash(error, "error")
        return redirect(url_for("home"))

    try:
        db = get_db()
        cursor = db.cursor()
        try:
            query = """
                INSERT INTO students (owner_id, name, roll_no, branch, email, phone)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            cursor.execute(
                query,
                (
                    owner_id,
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
def edit_student(id):
    """Display the edit form for this browser's student or save updated details."""
    owner_id = get_owner_id()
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
                WHERE id = %s AND owner_id = %s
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
                    owner_id,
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
            """
            SELECT id, name, roll_no, branch, email, phone
            FROM students
            WHERE id = %s AND owner_id = %s
            """,
            (id, owner_id),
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
def delete_student(id):
    """Delete a student record owned by this browser."""
    owner_id = get_owner_id()
    try:
        db = get_db()
        cursor = db.cursor()
        try:
            cursor.execute(
                "DELETE FROM students WHERE id = %s AND owner_id = %s",
                (id, owner_id),
            )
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
def search_student():
    """Search this browser's students by name or roll number."""
    owner_id = get_owner_id()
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
                WHERE owner_id = %s
                  AND (name LIKE %s ESCAPE '!' OR roll_no LIKE %s ESCAPE '!')
                ORDER BY id ASC
            """
            cursor.execute(query, (owner_id, pattern, pattern))
            students = cursor.fetchall()

            cursor.execute(
                "SELECT COUNT(*) AS total FROM students WHERE owner_id = %s",
                (owner_id,),
            )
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

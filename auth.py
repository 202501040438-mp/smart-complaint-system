import hmac
from datetime import datetime, timezone
from functools import wraps

from flask import redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_setting
from escalation import format_timestamp


# Require any signed-in user before opening protected app routes.
def login_required(route_fn):
    @wraps(route_fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_role"):
            return redirect(url_for("auth_page"))
        return route_fn(*args, **kwargs)

    return wrapper


# Require an administrator session before opening admin routes.
def admin_required(route_fn):
    @wraps(route_fn)
    def wrapper(*args, **kwargs):
        if session.get("user_role") != "admin":
            return redirect(url_for("auth_page"))
        return route_fn(*args, **kwargs)

    return wrapper


# Require a staff or administrator session for queue updates.
def staff_or_admin_required(route_fn):
    @wraps(route_fn)
    def wrapper(*args, **kwargs):
        if session.get("user_role") not in ("staff", "admin"):
            return redirect(url_for("auth_page"))
        return route_fn(*args, **kwargs)

    return wrapper


# Verify credentials against the .env admin account or the users table.
def authenticate_user(con, identifier, password):
    ident = (identifier or "").strip()
    admin_user = get_setting("ADMIN_USERNAME")
    admin_pass = get_setting("ADMIN_PASSWORD")

    if admin_user and admin_pass:
        if hmac.compare_digest(ident, admin_user) and hmac.compare_digest(password or "", admin_pass):
            return {"name": "Administrator", "email": admin_user, "role": "admin", "department": ""}

    row = con.execute(
        "SELECT name, email, password_hash, role, department FROM users WHERE email = ?",
        (ident.lower(),),
    ).fetchone()
    if row and check_password_hash(row[2], password or ""):
        return {"name": row[0], "email": row[1], "role": row[3], "department": row[4] or ""}
    return None


# Validate and create a new Student account with a hashed password.
def register_student(con, name, email, password, confirm_password):
    clean_name = (name or "").strip()
    clean_email = (email or "").strip().lower()
    if not clean_name:
        return None, "Please enter your full name."
    if "@" not in clean_email or "." not in clean_email:
        return None, "Please enter a valid email address."
    if len(password or "") < 6:
        return None, "Password must be at least 6 characters long."
    if password != confirm_password:
        return None, "Passwords do not match."

    exists = con.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
    if exists:
        return None, "That email is already registered. Please log in instead."

    now_str = format_timestamp(datetime.now(timezone.utc).replace(tzinfo=None))
    con.execute(
        """
        INSERT INTO users (name, email, password_hash, role, department, created_at)
        VALUES (?, ?, ?, 'student', '', ?)
        """,
        (clean_name, clean_email, generate_password_hash(password), now_str),
    )
    con.commit()
    return {"name": clean_name, "email": clean_email, "role": "student", "department": ""}, ""


# Store authenticated user fields inside the Flask session.
def set_user_session(user):
    session.clear()
    session["user_name"] = user["name"]
    session["user_email"] = user["email"]
    session["user_role"] = user["role"]
    session["user_department"] = user.get("department", "")
    session["admin_logged_in"] = user["role"] == "admin"


# Clear all session data when logging out.
def clear_user_session():
    session.clear()


# Return the home route URL appropriate for each user role.
def redirect_for_role(role):
    if role == "admin":
        return redirect(url_for("admin_bp.admin_dashboard"))
    if role == "staff":
        return redirect(url_for("admin_bp.staff_queue"))
    return redirect(url_for("student_home"))

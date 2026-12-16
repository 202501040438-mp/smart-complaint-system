import os

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for

from admin_routes import admin_bp
from auth import (
    authenticate_user,
    clear_user_session,
    login_required,
    redirect_for_role,
    register_student,
    set_user_session,
)
from complaints_helper import COMPLAINT_COLS, build_meta, save_complaint
from db import get_db, get_setting
from escalation import fetch_escalation_logs, get_level_label, get_virtual_now, run_escalation_check
from migrate import migrate_database
from ml_utils import load_model
from seed import run_seed

app = Flask(__name__)
app.secret_key = get_setting("SECRET_KEY", "local-development-key-change-before-deployment")
app.register_blueprint(admin_bp)
model = load_model()
migrate_database()
if os.getenv("VERCEL"):
    run_seed()


# Render the public home page with overview, 3 steps, and escalation note.
@app.route("/")
def home():
    return render_template("index.html")


# Render and handle the login page for students, staff, and admin.
@app.route("/login", methods=["GET", "POST"])
@app.route("/admin_login", methods=["GET", "POST"])
def login_page():
    error = ""
    if request.method == "POST":
        identifier = request.form.get("identifier") or request.form.get("username")
        password = request.form.get("password")
        con = get_db()
        user = authenticate_user(con, identifier, password)
        con.close()
        if user:
            set_user_session(user)
            return redirect_for_role(user["role"])
        error = "Invalid email/username or password."
    return render_template("login.html", error=error)


# Render and handle student account registration.
@app.route("/register", methods=["GET", "POST"])
def register_page():
    error = ""
    if request.method == "POST":
        con = get_db()
        user, error = register_student(
            con,
            request.form.get("name"),
            request.form.get("email"),
            request.form.get("password"),
            request.form.get("confirm_password"),
        )
        con.close()
        if user:
            set_user_session(user)
            flash("Account created. Welcome!", "success")
            return redirect_for_role(user["role"])
    return render_template("register.html", error=error)


# Log out the current user and return to the home page.
@app.route("/logout")
@app.route("/admin_logout")
def logout():
    clear_user_session()
    return redirect(url_for("home"))


# Render the Student Home page inside the student sidebar layout.
@app.route("/student")
@login_required
def student_home():
    con = get_db()
    run_escalation_check(con)
    rows = con.execute(
        f"SELECT {COMPLAINT_COLS} FROM complaints WHERE user_email = ? OR name = ? ORDER BY id DESC",
        (session.get("user_email", ""), session.get("user_name", "")),
    ).fetchall()
    con.close()
    total = len(rows)
    resolved = sum(1 for r in rows if r[7] == "Resolved")
    open_cnt = total - resolved
    return render_template("student_home.html", total=total, open_cnt=open_cnt, resolved=resolved)


# Render the student complaint submission page.
@app.route("/report")
@login_required
def report_page():
    return render_template("report.html")


# Handle complaint form submission and show a plain confirmation summary.
@app.route("/submit", methods=["POST"])
def submit():
    name = request.form.get("name") or session.get("user_name") or "Student"
    description = (request.form.get("description") or "").strip()
    if not description:
        flash("Please enter a complaint description.", "error")
        return redirect(url_for("report_page") if session.get("user_role") else url_for("home"))

    cid, due_at, details = save_complaint(model, name, description, session.get("user_email", ""))
    return render_template(
        "submit_success.html",
        complaint_id=cid,
        name=name,
        category=details["category"],
        priority=details["priority"],
        department=details["department"],
        status="Submitted",
        due_at=due_at,
        level_label=get_level_label(0),
    )


# Expose the REST API endpoint for submitting a complaint as JSON.
@app.route("/api/complaints", methods=["POST"])
def api_create_complaint():
    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "Student").strip()
    desc = (payload.get("description") or "").strip()
    if not desc:
        return jsonify({"error": "description is required"}), 400
    cid, _, details = save_complaint(model, name, desc, session.get("user_email", ""))
    return jsonify({
        "complaint_id": cid,
        "category": details["category"],
        "priority": details["priority"],
        "department": details["department"],
        "status": "Submitted",
    }), 201


# Render the logged-in student's complaints table.
@app.route("/my_complaints")
@login_required
def my_complaints():
    con = get_db()
    run_escalation_check(con)
    virtual_now = get_virtual_now(con)
    rows = con.execute(
        f"SELECT {COMPLAINT_COLS} FROM complaints WHERE user_email = ? OR name = ? ORDER BY id DESC",
        (session.get("user_email", ""), session.get("user_name", "")),
    ).fetchall()
    con.close()
    items = [{"row": r, "meta": build_meta(r, virtual_now)} for r in rows]
    return render_template("my_complaints.html", items=items)


# Render complaint details with status, remarks, level, time remaining, and history.
@app.route("/complaint/<complaint_id>")
@app.route("/track", methods=["GET", "POST"])
def complaint_detail(complaint_id=None):
    lookup_id = (complaint_id or request.form.get("complaint_id") or request.args.get("complaint_id") or "").strip().upper()
    complaint, meta, logs, message = None, None, [], ""
    con = get_db()
    run_escalation_check(con)
    if lookup_id:
        virtual_now = get_virtual_now(con)
        complaint = con.execute(f"SELECT {COMPLAINT_COLS} FROM complaints WHERE complaint_id = ?", (lookup_id,)).fetchone()
        if complaint is None:
            message = "Complaint ID not found. Please check the ticket ID."
        else:
            meta = build_meta(complaint, virtual_now)
            logs = fetch_escalation_logs(con, lookup_id)
    con.close()
    return render_template("track.html", complaint=complaint, meta=meta, logs=logs, message=message, lookup_id=lookup_id)


# Render the plain-language How It Works page.
@app.route("/how-it-works")
def how_it_works():
    return render_template("how_it_works.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

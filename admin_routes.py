import json
import os

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from auth import admin_required, staff_or_admin_required
from complaints_helper import COMPLAINT_COLS, build_meta, fetch_filtered_complaints
from db import get_db
from escalation import (
    add_demo_offset_hours,
    get_dashboard_counts,
    get_demo_offset_hours,
    get_virtual_now,
    run_escalation_check,
)
from ml_utils import DEPARTMENTS

admin_bp = Blueprint("admin_bp", __name__)


# Render the Admin Dashboard with database counts, overdue list, and demo control.
@admin_bp.route("/admin")
@admin_required
def admin_dashboard():
    con = get_db()
    run_escalation_check(con)
    virtual_now = get_virtual_now(con)
    counts = get_dashboard_counts(con, virtual_now)
    offset = get_demo_offset_hours(con)
    all_rows = con.execute(f"SELECT {COMPLAINT_COLS} FROM complaints ORDER BY id DESC").fetchall()
    con.close()

    overdue_escalated = []
    for r in all_rows:
        meta = build_meta(r, virtual_now)
        if r[7] != "Resolved" and ((meta["seconds_remaining"] or 1) <= 0 or (r[10] or 0) > 0):
            overdue_escalated.append({"row": r, "meta": meta})
    overdue_escalated.sort(key=lambda x: x["meta"]["seconds_remaining"] or 99999999)

    return render_template(
        "dashboard.html",
        counts=counts,
        overdue_escalated=overdue_escalated,
        demo_offset_hours=offset,
    )


# Render the All Complaints admin table with category, priority, and status filters.
@admin_bp.route("/admin/complaints")
@admin_required
def all_complaints():
    cat = request.args.get("category", "")
    prio = request.args.get("priority", "")
    stat = request.args.get("status", "")
    con = get_db()
    run_escalation_check(con)
    virtual_now = get_virtual_now(con)
    rows = fetch_filtered_complaints(con, cat, prio, stat)
    con.close()
    items = [{"row": r, "meta": build_meta(r, virtual_now)} for r in rows]
    return render_template(
        "all_complaints.html",
        items=items,
        filter_cat=cat,
        filter_prio=prio,
        filter_stat=stat,
        categories=sorted(DEPARTMENTS.keys()),
    )


# Render only the logged-in staff member's department complaint queue.
@admin_bp.route("/staff")
@staff_or_admin_required
def staff_queue():
    dept_list = sorted(set(DEPARTMENTS.values()))
    dept = session.get("user_department") or request.args.get("department") or dept_list[0]
    con = get_db()
    run_escalation_check(con)
    virtual_now = get_virtual_now(con)
    rows = con.execute(
        f"SELECT {COMPLAINT_COLS} FROM complaints WHERE department = ? ORDER BY id DESC",
        (dept,),
    ).fetchall()
    con.close()
    items = [{"row": r, "meta": build_meta(r, virtual_now)} for r in rows]
    return render_template("staff.html", department=dept, departments=dept_list, items=items)


# Validate complaint ID and status, update SQLite, and redirect with feedback.
@admin_bp.route("/update_status", methods=["POST"])
@staff_or_admin_required
def update_status():
    cid = (request.form.get("complaint_id") or "").strip().upper()
    new_status = (request.form.get("status") or "").strip()
    remarks = (request.form.get("remarks") or "").strip()
    next_target = request.form.get("next", "")

    fallback_url = url_for("admin_bp.staff_queue") if session.get("user_role") == "staff" else url_for("admin_bp.all_complaints")
    redirect_url = next_target if next_target.startswith("/") else fallback_url

    if not cid or new_status not in ("Submitted", "In Progress", "Resolved"):
        flash("Invalid complaint ID or status selected.", "error")
        return redirect(redirect_url)

    con = get_db()
    existing = con.execute("SELECT department FROM complaints WHERE complaint_id = ?", (cid,)).fetchone()
    if not existing:
        con.close()
        flash(f"Complaint {cid} was not found.", "error")
        return redirect(redirect_url)

    if session.get("user_role") == "staff" and existing[0] != session.get("user_department"):
        con.close()
        flash("You can only update complaints assigned to your department.", "error")
        return redirect(redirect_url)

    cur = con.cursor()
    cur.execute("UPDATE complaints SET status = ?, remarks = ? WHERE complaint_id = ?", (new_status, remarks, cid))
    updated_rows = cur.rowcount
    con.commit()
    con.close()

    if updated_rows == 1:
        flash(f"Updated {cid} to {new_status}.", "success")
    else:
        flash(f"Failed to update {cid}.", "error")
    return redirect(redirect_url)


# Advance the admin demo clock by 24 hours and trigger escalation checks.
@admin_bp.route("/admin/simulate_time", methods=["POST"])
@admin_required
def simulate_time():
    con = get_db()
    add_demo_offset_hours(con, 24)
    run_escalation_check(con)
    con.close()
    flash("Demo clock moved forward +24 hours.", "success")
    return redirect(url_for("admin_bp.admin_dashboard"))


# Reset the admin demo clock offset back to zero hours.
@admin_bp.route("/admin/reset_demo_time", methods=["POST"])
@admin_required
def reset_demo_time():
    con = get_db()
    con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('demo_time_offset_hours', '0')")
    con.commit()
    con.close()
    flash("Demo clock reset to 0 hours.", "success")
    return redirect(url_for("admin_bp.admin_dashboard"))


# Render the admin-only Model Evaluation page from saved metrics and charts.
@admin_bp.route("/evaluation")
@admin_required
def evaluation_page():
    metrics_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_metrics.json")
    with open(metrics_path, "r", encoding="utf-8") as mf:
        metrics = json.load(mf)
    return render_template("evaluation.html", metrics=metrics)

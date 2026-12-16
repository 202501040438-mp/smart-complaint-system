from db import get_db
from escalation import (
    compute_due_at,
    format_time_remaining,
    format_timestamp,
    get_level_label,
    get_seconds_remaining,
    get_virtual_now,
)
from ml_utils import predict_details


COMPLAINT_COLS = (
    "id, complaint_id, name, description, category, priority, department, "
    "status, created_at, due_at, escalation_level, remarks, user_email"
)


# Build display metadata for a complaint row including level and countdown seconds.
def build_meta(row, virtual_now):
    status = row[7]
    due_at = row[9] if len(row) > 9 else ""
    level = (row[10] if len(row) > 10 else 0) or 0
    remarks = (row[11] if len(row) > 11 else "") or ""
    return {
        "created_at": (row[8] if len(row) > 8 else "") or "",
        "due_at": due_at,
        "escalation_level": level,
        "level_label": get_level_label(level),
        "time_remaining": format_time_remaining(due_at, virtual_now, status),
        "seconds_remaining": get_seconds_remaining(due_at, virtual_now, status),
        "remarks": remarks,
    }


# Save a new complaint record and return its formatted ID, due time, and prediction.
def save_complaint(model, name, description, user_email=""):
    details = predict_details(model, description)
    con = get_db()
    now_dt = get_virtual_now(con)
    created_at = format_timestamp(now_dt)
    due_at = compute_due_at(details["priority"], now_dt)
    cur = con.cursor()
    cur.execute(
        """
        INSERT INTO complaints
        (name, description, category, priority, department, status,
         created_at, due_at, escalation_level, remarks, user_email)
        VALUES (?, ?, ?, ?, ?, 'Submitted', ?, ?, 0, '', ?)
        """,
        (name, description, details["category"], details["priority"],
         details["department"], created_at, due_at, user_email),
    )
    rid = cur.lastrowid
    cid = f"CMP-{rid:04d}"
    cur.execute("UPDATE complaints SET complaint_id = ? WHERE id = ?", (cid, rid))
    con.commit()
    con.close()
    return cid, due_at, details


# Fetch complaints optionally filtered by category, priority, and status.
def fetch_filtered_complaints(con, category="", priority="", status=""):
    clauses = []
    params = []
    if category:
        clauses.append("category = ?")
        params.append(category)
    if priority:
        clauses.append("priority = ?")
        params.append(priority)
    if status:
        clauses.append("status = ?")
        params.append(status)
    where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    return con.execute(f"SELECT {COMPLAINT_COLS} FROM complaints{where_sql} ORDER BY id DESC", params).fetchall()

from datetime import datetime, timedelta, timezone

# Due hours for each priority level (edit this dictionary to change SLAs).
PRIORITY_DUE_HOURS = {
    "High": 24,
    "Medium": 72,
    "Low": 168,
}

# Human-readable labels for the three escalation levels.
ESCALATION_LEVELS = {
    0: "Department Staff",
    1: "Department Head",
    2: "Principal's Office",
}


# Parse a database timestamp string into a UTC naive datetime object.
def parse_timestamp(ts_str):
    return datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")


# Format a datetime object into a consistent database timestamp string.
def format_timestamp(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


# Read the admin demo clock offset in hours from the settings table.
def get_demo_offset_hours(con):
    row = con.execute(
        "SELECT value FROM settings WHERE key = 'demo_time_offset_hours'"
    ).fetchone()
    if not row:
        return 0
    try:
        return int(row[0])
    except (TypeError, ValueError):
        return 0


# Add hours to the admin demo clock offset in the settings table.
def add_demo_offset_hours(con, hours=24):
    updated = get_demo_offset_hours(con) + hours
    con.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('demo_time_offset_hours', ?)",
        (str(updated),),
    )
    con.commit()
    return updated


# Return the current virtual UTC time including the admin demo offset.
def get_virtual_now(con):
    offset = get_demo_offset_hours(con)
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=offset)


# Compute the due timestamp string for a given priority and start time.
def compute_due_at(priority, start_dt):
    hours = PRIORITY_DUE_HOURS.get(priority, 72)
    return format_timestamp(start_dt + timedelta(hours=hours))


# Return the label for a numeric escalation level.
def get_level_label(level):
    return ESCALATION_LEVELS.get(level, "Principal's Office")


# Return signed seconds remaining until due time, or None when resolved.
def get_seconds_remaining(due_at_str, virtual_now, status):
    if status == "Resolved" or not due_at_str:
        return None
    diff = parse_timestamp(due_at_str) - virtual_now
    return int(diff.total_seconds())


# Format remaining time into a readable countdown string.
def format_time_remaining(due_at_str, virtual_now, status):
    if status == "Resolved":
        return "Completed"
    secs = get_seconds_remaining(due_at_str, virtual_now, status)
    if secs is None:
        return "Not scheduled"
    if secs <= 0:
        overdue = abs(secs) // 60
        hrs, mins = divmod(overdue, 60)
        return f"Overdue by {hrs}h {mins}m"
    days, rem_hours = divmod(secs // 3600, 24)
    mins = (secs % 3600) // 60
    if days > 0:
        return f"{days}d {rem_hours}h remaining"
    return f"{rem_hours}h {mins}m remaining"


# Check all open complaints and escalate any whose due time has passed.
def run_escalation_check(con):
    virtual_now = get_virtual_now(con)
    now_str = format_timestamp(virtual_now)
    overdue_rows = con.execute(
        """
        SELECT complaint_id, priority, escalation_level
        FROM complaints
        WHERE status != 'Resolved'
          AND escalation_level < 2
          AND due_at IS NOT NULL
          AND due_at <= ?
        """,
        (now_str,),
    ).fetchall()

    for complaint_id, priority, current_level in overdue_rows:
        from_lvl = current_level or 0
        to_lvl = min(from_lvl + 1, 2)
        hours = PRIORITY_DUE_HOURS.get(priority, 72)
        new_due = compute_due_at(priority, virtual_now)
        reason = f"No action within {hours} hours"
        con.execute(
            "UPDATE complaints SET escalation_level = ?, due_at = ? WHERE complaint_id = ?",
            (to_lvl, new_due, complaint_id),
        )
        con.execute(
            """
            INSERT INTO escalation_log (complaint_id, from_level, to_level, time, reason)
            VALUES (?, ?, ?, ?, ?)
            """,
            (complaint_id, from_lvl, to_lvl, now_str, reason),
        )

    if overdue_rows:
        con.commit()
    return len(overdue_rows)


# Fetch formatted escalation log entries for a single complaint.
def fetch_escalation_logs(con, complaint_id):
    rows = con.execute(
        """
        SELECT from_level, to_level, time, reason
        FROM escalation_log
        WHERE complaint_id = ?
        ORDER BY id DESC
        """,
        (complaint_id,),
    ).fetchall()
    return [
        {
            "from_level": r[0],
            "from_label": get_level_label(r[0]),
            "to_level": r[1],
            "to_label": get_level_label(r[1]),
            "time": r[2],
            "reason": r[3],
        }
        for r in rows
    ]


# Count Open, Resolved, Overdue, and Escalated complaints from the database.
def get_dashboard_counts(con, virtual_now):
    now_str = format_timestamp(virtual_now)
    open_cnt = con.execute(
        "SELECT COUNT(*) FROM complaints WHERE status != 'Resolved'"
    ).fetchone()[0]
    resolved_cnt = con.execute(
        "SELECT COUNT(*) FROM complaints WHERE status = 'Resolved'"
    ).fetchone()[0]
    overdue_cnt = con.execute(
        """
        SELECT COUNT(*) FROM complaints
        WHERE status != 'Resolved' AND due_at IS NOT NULL AND due_at <= ?
        """,
        (now_str,),
    ).fetchone()[0]
    escalated_cnt = con.execute(
        "SELECT COUNT(*) FROM complaints WHERE status != 'Resolved' AND escalation_level > 0"
    ).fetchone()[0]
    return {
        "open": open_cnt,
        "resolved": resolved_cnt,
        "overdue": overdue_cnt,
        "escalated": escalated_cnt,
    }

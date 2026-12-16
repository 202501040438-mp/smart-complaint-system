from datetime import datetime, timedelta, timezone

from db import get_db
from escalation import PRIORITY_DUE_HOURS, format_timestamp


# Create core tables and add escalation/auth columns without deleting data.
def migrate_database(con=None):
    close_after = con is None
    con = con or get_db()
    cur = con.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT,
            name TEXT,
            description TEXT,
            category TEXT,
            priority TEXT,
            department TEXT,
            status TEXT
        )
        """
    )

    existing_cols = {
        row[1] for row in cur.execute("PRAGMA table_info(complaints)").fetchall()
    }
    needed_cols = [
        ("created_at", "TEXT"),
        ("due_at", "TEXT"),
        ("escalation_level", "INTEGER DEFAULT 0"),
        ("remarks", "TEXT DEFAULT ''"),
        ("user_email", "TEXT DEFAULT ''"),
    ]
    for col_name, col_type in needed_cols:
        if col_name not in existing_cols:
            cur.execute(f"ALTER TABLE complaints ADD COLUMN {col_name} {col_type}")

    # Copy any legacy resolution_note values into remarks without losing text.
    if "resolution_note" in existing_cols:
        cur.execute(
            """
            UPDATE complaints
            SET remarks = resolution_note
            WHERE (remarks IS NULL OR remarks = '') AND resolution_note IS NOT NULL AND resolution_note != ''
            """
        )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS escalation_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT,
            from_level INTEGER,
            to_level INTEGER,
            time TEXT,
            reason TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )
    cur.execute(
        "INSERT OR IGNORE INTO settings (key, value) VALUES ('demo_time_offset_hours', '0')"
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            department TEXT DEFAULT '',
            created_at TEXT
        )
        """
    )

    # Preserve any student accounts from an earlier students table if present.
    has_students = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='students'"
    ).fetchone()
    if has_students:
        old_students = cur.execute(
            "SELECT student_name, email, password_hash, created_at FROM students"
        ).fetchall()
        for s_name, s_email, s_hash, s_created in old_students:
            cur.execute(
                """
                INSERT OR IGNORE INTO users (name, email, password_hash, role, department, created_at)
                VALUES (?, ?, ?, 'student', '', ?)
                """,
                (s_name, s_email, s_hash, s_created),
            )

    # Remove deprecated supporters table from simplified schema.
    cur.execute("DROP TABLE IF EXISTS supporters")

    # Backfill created_at, due_at, and escalation_level for legacy complaints.
    now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
    now_str = format_timestamp(now_dt)
    rows = cur.execute(
        "SELECT id, priority, created_at, due_at, escalation_level FROM complaints"
    ).fetchall()
    for row_id, priority, created_at, due_at, esc_level in rows:
        new_created = created_at or now_str
        hours = PRIORITY_DUE_HOURS.get(priority, 72)
        if not due_at:
            base_dt = datetime.strptime(new_created, "%Y-%m-%d %H:%M:%S")
            new_due = format_timestamp(base_dt + timedelta(hours=hours))
        else:
            new_due = due_at
        new_level = 0 if esc_level is None else esc_level
        cur.execute(
            "UPDATE complaints SET created_at = ?, due_at = ?, escalation_level = ? WHERE id = ?",
            (new_created, new_due, new_level, row_id),
        )

    con.commit()
    if close_after:
        con.close()


if __name__ == "__main__":
    migrate_database()
    print("Migration completed without deleting existing data.")

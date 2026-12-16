from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash

from db import get_db
from escalation import PRIORITY_DUE_HOURS, format_timestamp
from migrate import migrate_database
from ml_utils import DEPARTMENTS, assign_priority, clean_text, load_model

# Department staff accounts so each department can log in to its queue.
STAFF_ACCOUNTS = [
    ("Electrical Staff", "electrical@campus.edu", "staff123", "Electrical Maintenance"),
    ("Plumbing Staff", "plumbing@campus.edu", "staff123", "Plumbing/Maintenance"),
    ("IT Support Staff", "it@campus.edu", "staff123", "IT Support"),
    ("Hostel Staff", "hostel@campus.edu", "staff123", "Hostel Administration"),
    ("Academic Staff", "academic@campus.edu", "staff123", "Academic Office"),
    ("Housekeeping Staff", "housekeeping@campus.edu", "staff123", "Housekeeping"),
    ("Facilities Staff", "facilities@campus.edu", "staff123", "Facilities/Maintenance"),
]

SAMPLE_COMPLAINTS = [
    ("Rohan Kulkarni", "Exposed wire near electrical panel in Hostel Block A is unsafe", "Submitted", 30, 1, ""),
    ("Sneha Nair", "Wi-Fi not working in hostel block B second floor since yesterday", "In Progress", 40, 0, ""),
    ("Priya Deshmukh", "Ceiling fan not working in classroom 204 during lectures", "Submitted", 50, 0, ""),
    ("Karan Verma", "Library reading hall AC not working causing significant inconvenience", "In Progress", 96, 1, ""),
    ("Devika Menon", "Bathroom door lock broken in Hostel Block A third floor", "Resolved", 72, 0, "Replaced latch and verified lock."),
]


# Seed department staff accounts without overwriting existing users.
def seed_staff_accounts(con):
    now_str = format_timestamp(datetime.now(timezone.utc).replace(tzinfo=None))
    for name, email, password, dept in STAFF_ACCOUNTS:
        con.execute(
            """
            INSERT OR IGNORE INTO users (name, email, password_hash, role, department, created_at)
            VALUES (?, ?, ?, 'staff', ?, ?)
            """,
            (name, email, generate_password_hash(password), dept, now_str),
        )


# Seed sample complaints only when the complaints table has fewer than 5 rows.
def seed_sample_complaints(con):
    count = con.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
    if count >= 5:
        return 0
    model = load_model()
    now_dt = datetime.now(timezone.utc).replace(tzinfo=None)
    inserted = 0
    for name, desc, status, age_hrs, level, remarks in SAMPLE_COMPLAINTS:
        cleaned = clean_text(desc) or desc.lower()
        category = model.predict([cleaned])[0]
        priority = assign_priority(desc)
        dept = DEPARTMENTS[category]
        created_dt = now_dt - timedelta(hours=age_hrs)
        sla = PRIORITY_DUE_HOURS.get(priority, 72)
        due_dt = created_dt + timedelta(hours=sla * (level + 1))
        cur = con.cursor()
        cur.execute(
            """
            INSERT INTO complaints
            (name, description, category, priority, department, status,
             created_at, due_at, escalation_level, remarks, user_email)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '')
            """,
            (name, desc, category, priority, dept, status,
             format_timestamp(created_dt), format_timestamp(due_dt), level, remarks),
        )
        rid = cur.lastrowid
        cur.execute("UPDATE complaints SET complaint_id = ? WHERE id = ?", (f"CMP-{rid:04d}", rid))
        inserted += 1
    return inserted


# Run migration and seed accounts safely while preserving existing records.
def run_seed():
    con = get_db()
    migrate_database(con)
    seed_staff_accounts(con)
    added = seed_sample_complaints(con)
    con.commit()
    con.close()
    print(f"Seed complete. Staff accounts ensured; {added} new sample complaints added.")


if __name__ == "__main__":
    run_seed()

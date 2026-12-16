# Project Explanation (Semester 3 Guide)

## 1. How Frontend, Flask, and SQLite Connect
- **Frontend (HTML + CSS in `templates/` and `static/css/style.css`):** The pages the user sees in the browser. Forms send data (`POST` or `GET`) to Flask routes.
- **Flask (`app.py` and `admin_routes.py`):** The Python backend server. It receives form submissions, runs the ML classifier, checks user roles in `session`, and renders HTML templates with fresh database data.
- **SQLite (`database.db` via `db.py`):** Built-in Python `sqlite3` database that acts like a permanent register book storing `complaints`, `users`, `escalation_log`, and `settings`.

---

## 2. Path of One Complaint (Submit to Resolved)
1. A student logs in (`/login`) and submits a complaint on `/report` (`POST /submit` → `submit()` in `app.py`).
2. `save_complaint()` in `complaints_helper.py` calls `predict_details()` in `ml_utils.py`, which cleans the text with NLTK (`clean_text()`), predicts the category (`model.predict()`), assigns priority (`assign_priority()`), and maps the department (`DEPARTMENTS`).
3. `compute_due_at()` in `escalation.py` sets a due deadline (`24h` High, `72h` Medium, `7d` Low) and inserts the row into `complaints` with status `Submitted` and `escalation_level = 0`, generating an ID like `CMP-0033`.
4. When Admin opens `/admin/complaints` (`all_complaints()`), picks `In Progress` or `Resolved`, adds a remark, and clicks **Update**, the form submits `POST /update_status` (`update_status()` in `admin_routes.py`).
5. `update_status()` verifies the complaint exists, runs `UPDATE complaints SET status = ?, remarks = ? WHERE complaint_id = ?`, commits to SQLite, flashes a confirmation message, and redirects back.
6. When the student opens **My Complaints** (`/my_complaints`) or `/complaint/<id>`, Flask reads the updated row directly from SQLite and shows the new status and remark.

---

## 3. What TF-IDF and Logistic Regression Do
**TF-IDF (Term Frequency–Inverse Document Frequency):** Computers cannot read raw English sentences directly, so TF-IDF converts each cleaned complaint into a list of numbers. Words that appear often in one complaint (like `"wifi"` or `"pipe"`) but rarely across all other complaints receive higher weights, while common filler words receive lower weights.

**Logistic Regression:** Logistic Regression takes those TF-IDF word weights and multiplies them by learned scores for each of the 7 complaint categories. It picks the category with the highest score as the predicted department category (`Internet/Wi-Fi`, `Electrical`, `Plumbing`, `Hostel`, `Academic/Administrative`, `Cleanliness`, or `Infrastructure`).

---

## 4. How Priority and Department Are Chosen
- **Priority (`assign_priority()` in `ml_utils.py`):** Checks the raw complaint text for urgency keywords. Words like `emergency`, `fire`, `flooding`, `unsafe`, or `exposed wire` give **High**; words like `not working`, `repeated issue`, or `significant inconvenience` give **Medium**; anything else gives **Low**.
- **Department (`DEPARTMENTS` in `ml_utils.py`):** A Python dictionary maps each of the 7 predicted categories directly to its campus office (for example, `Internet/Wi-Fi` → `IT Support`).

---

## 5. How the Admin Update Works
Each row in **All Complaints** (`/admin/complaints`) has its own HTML `<form method="POST" action="/update_status">` containing a hidden `complaint_id`, a `status` dropdown (`Submitted`, `In Progress`, `Resolved`), a `remarks` input, and an **Update** button. When clicked, `update_status()` in `admin_routes.py` validates the ID and status, runs an SQL `UPDATE` on `complaints`, calls `con.commit()`, and flashes a success message only if `cur.rowcount == 1`. Because the status is committed to SQLite, it stays after page refresh and across logout/login.

---

## 6. How Escalation Works
In `escalation.py`, `PRIORITY_DUE_HOURS` maps `High` to `24` hours, `Medium` to `72` hours, and `Low` to `168` hours (7 days). Every complaint starts at **Level 0 (Department Staff)**. Whenever a dashboard or complaint detail page loads, `run_escalation_check()` checks open complaints (`status != 'Resolved'`) whose `due_at` has passed: it moves them up one level (`0 → 1 Department Head → 2 Principal's Office`), sets a fresh deadline, and writes a row to `escalation_log`. The admin `"Simulate +24 hours"` demo button adds `24` to `demo_time_offset_hours` in the `settings` table so escalation can be demonstrated live.

---

## 7. 10 Viva Questions & Short Answers

1. **Q: Why does Admin Update use a real HTML form POST instead of only JavaScript?**
   **A:** Submitting a form to `/update_status` updates `database.db` in SQLite and commits it, so the change persists after refresh and logout/login.
2. **Q: How does `update_status()` prevent false success messages?**
   **A:** It checks `complaint_id` exists, validates the status string, checks `cur.rowcount == 1` after `UPDATE`, and flashes an error if the ticket was not found.
3. **Q: Why use SQLite via Python's built-in `sqlite3`?**
   **A:** It needs zero external database setup, stores all tables in one portable `database.db` file, and keeps SQL queries clear to read.
4. **Q: What does NLTK do in `ml_utils.py`?**
   **A:** `clean_text()` lowercases text, strips punctuation, tokenizes words with `word_tokenize`, and removes stopwords like `"is"` and `"the"`.
5. **Q: Why does `assign_priority()` run on the original text instead of the NLTK-cleaned text?**
   **A:** NLTK removes `"not"` as a stopword, which would break matching the Medium priority keyword `"not working"`.
6. **Q: Why compare Logistic Regression with Naive Bayes and Linear SVM in `train_model.py`?**
   **A:** Comparing three classic text classifiers on the same 75/25 stratified split justifies our model choice with real Matplotlib/Seaborn charts.
7. **Q: How does `run_escalation_check()` work without a background worker?**
   **A:** It runs on the server each time a dashboard or complaint detail page loads, promoting overdue open tickets and writing to `escalation_log`.
8. **Q: How are user passwords stored safely?**
   **A:** `register_student()` in `auth.py` hashes passwords with Werkzeug's `generate_password_hash()` before storing them in the `users` table.
9. **Q: Can a student register themselves as an Admin or Staff?**
   **A:** No. `register_student()` always assigns `role = 'student'` on the server and never accepts a role parameter from the form.
10. **Q: How did `migrate.py` add new columns without deleting old complaints?**
    **A:** It inspects `PRAGMA table_info(complaints)` and only runs `ALTER TABLE ... ADD COLUMN` for missing columns.

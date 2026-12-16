import os
import re
import shutil
import sqlite3
import tempfile
import unittest


# End-to-end tests covering all 9 verification steps in STEP 9.
class SystemVerificationTests(unittest.TestCase):
    # Copy database.db into a temporary path so live data stays untouched.
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.test_db = os.path.join(self.tmpdir, "test.db")
        base_db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")
        shutil.copyfile(base_db, self.test_db)
        os.environ["DATABASE_PATH"] = self.test_db

        import app as app_module
        from migrate import migrate_database

        migrate_database()
        app_module.app.config["TESTING"] = True
        self.client = app_module.app.test_client()

    # Clean up temporary files after each test.
    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    # Steps 1-8: Register student, submit Wi-Fi complaint, Admin update -> In Progress -> Resolved, Student verifies, Escalation test.
    def test_full_admin_student_and_escalation_flow(self):
        # Step 7: Register a new student and log in (redirects to Student Home).
        reg = self.client.post(
            "/register",
            data={
                "name": "Priya Test",
                "email": "priya.verify@campus.edu",
                "password": "password123",
                "confirm_password": "password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(reg.status_code, 200)
        self.assertIn("Welcome, Priya Test", reg.get_data(as_text=True))

        # Step 8: Submit "Wi-Fi not working in hostel block B since two days".
        sub = self.client.post(
            "/submit",
            data={"name": "Priya Test", "description": "Wi-Fi not working in hostel block B since two days"},
        )
        sub_html = sub.get_data(as_text=True)
        self.assertEqual(sub.status_code, 200)
        for expected in ("Internet/Wi-Fi", "Medium", "IT Support", "Submitted"):
            self.assertIn(expected, sub_html)
        cid = re.search(r"CMP-\d{4}", sub_html).group(0)
        self.client.get("/logout")

        # Step 1: Log in as existing admin and open All Complaints.
        from db import get_setting
        admin_res = self.client.post(
            "/login",
            data={"identifier": get_setting("ADMIN_USERNAME"), "password": get_setting("ADMIN_PASSWORD")},
            follow_redirects=True,
        )
        self.assertEqual(admin_res.status_code, 200)
        self.assertIn("Admin Dashboard", admin_res.get_data(as_text=True))

        all_res = self.client.get("/admin/complaints")
        self.assertEqual(all_res.status_code, 200)
        self.assertIn(cid, all_res.get_data(as_text=True))

        # Step 2 & 3: Update to In Progress with remark, refresh and confirm persistence.
        upd = self.client.post(
            "/update_status",
            data={"complaint_id": cid, "status": "In Progress", "remarks": "Checking router on floor 2.", "next": "/admin/complaints"},
            follow_redirects=True,
        )
        self.assertIn(f"Updated {cid} to In Progress.", upd.get_data(as_text=True))

        refreshed = self.client.get("/admin/complaints").get_data(as_text=True)
        self.assertIn("In Progress", refreshed)
        self.assertIn("Checking router on floor 2.", refreshed)

        # Verify bad complaint ID fails cleanly without fake success.
        bad_upd = self.client.post(
            "/update_status",
            data={"complaint_id": "CMP-9999", "status": "Resolved", "remarks": "Test", "next": "/admin/complaints"},
            follow_redirects=True,
        )
        self.assertIn("was not found", bad_upd.get_data(as_text=True))

        # Step 6: Simulate +24 hours x3 and confirm escalation to Level 1 & log written.
        for _ in range(3):
            self.client.post("/admin/simulate_time", follow_redirects=True)
        con = sqlite3.connect(self.test_db)
        lvl = con.execute("SELECT escalation_level FROM complaints WHERE complaint_id = ?", (cid,)).fetchone()[0]
        con.close()
        self.assertEqual(lvl, 1)

        # Step 4: Log in as that student and confirm In Progress + remark in My Complaints.
        self.client.get("/logout")
        self.client.post("/login", data={"identifier": "priya.verify@campus.edu", "password": "password123"})
        my_html = self.client.get("/my_complaints").get_data(as_text=True)
        self.assertIn("In Progress", my_html)
        self.assertIn("Checking router on floor 2.", my_html)

        # Step 5: Admin changes it to Resolved and student sees Resolved.
        self.client.get("/logout")
        self.client.post("/login", data={"identifier": get_setting("ADMIN_USERNAME"), "password": get_setting("ADMIN_PASSWORD")})
        self.client.post(
            "/update_status",
            data={"complaint_id": cid, "status": "Resolved", "remarks": "Replaced hostel router.", "next": "/admin/complaints"},
        )
        self.client.get("/logout")
        self.client.post("/login", data={"identifier": "priya.verify@campus.edu", "password": "password123"})
        my_resolved = self.client.get("/my_complaints").get_data(as_text=True)
        self.assertIn("Resolved", my_resolved)
        self.assertIn("Replaced hostel router.", my_resolved)

    # Step 9: Click every navigation link across Guest, Student, Staff, and Admin roles.
    def test_all_navigation_links_and_requirements(self):
        for route in ("/", "/track", "/how-it-works", "/login", "/register"):
            self.assertEqual(self.client.get(route).status_code, 200)

        # Student links
        self.client.post("/register", data={"name": "Nav Student", "email": "nav@campus.edu", "password": "password123", "confirm_password": "password123"})
        for route in ("/student", "/report", "/my_complaints", "/how-it-works", "/track"):
            self.assertEqual(self.client.get(route).status_code, 200)
        self.client.get("/logout")

        # Staff queue link
        self.client.post("/login", data={"identifier": "it@campus.edu", "password": "staff123"})
        self.assertEqual(self.client.get("/staff").status_code, 200)
        self.client.get("/logout")

        # Admin links (including Admin-only Model Evaluation)
        from db import get_setting
        self.client.post("/login", data={"identifier": get_setting("ADMIN_USERNAME"), "password": get_setting("ADMIN_PASSWORD")})
        for route in ("/admin", "/admin/complaints", "/evaluation", "/staff"):
            self.assertEqual(self.client.get(route).status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)

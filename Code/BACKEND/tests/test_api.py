import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from app import User, create_app, db, seed_database


class CampusPulseApiTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
        })
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        seed_database()
        for name, email, role in (
            ("Lab Assistant", "assistant@uet.pk", "assistant"),
            ("Campus Admin", "admin@uet.pk", "admin"),
        ):
            db.session.add(User(
                name=name,
                email=email,
                role=role,
                password_hash=generate_password_hash("Campus@123"),
            ))
        db.session.commit()
        self.client = self.app.test_client()
        self.register_student()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def register_student(self):
        response = self.client.post("/api/register", json={
            "name": "Test Student",
            "email": "student@student.uet.pk",
            "password": "Student@123",
            "role": "student",
            "rollNo": "CS-810",
            "department": "Computer Science",
        })
        self.assertEqual(response.status_code, 201)

    def login(self, email, role):
        return self.client.post("/api/login", json={
            "email": email,
            "password": "Student@123" if role == "student" else "Campus@123",
            "role": role,
            "rollNo": "CS-810" if role == "student" else "",
        })

    def booking_payload(self):
        start = datetime.now() + timedelta(days=3)
        end = start + timedelta(hours=1)
        return {
            "res": 1,
            "date": start.strftime("%Y-%m-%d"),
            "start": start.strftime("%H:%M"),
            "end": end.strftime("%H:%M"),
        }

    def test_registration_enforces_role_domains_and_student_fields(self):
        response = self.client.post("/api/register", json={
            "name": "Invalid Student",
            "email": "invalid@uet.pk",
            "password": "Student@123",
            "role": "student",
            "rollNo": "CS-811",
            "department": "Computer Science",
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.get_json()["fields"])

        response = self.client.post("/api/register", json={
            "name": "Attacker Admin",
            "email": "admin@uet.pk",
            "password": "Student@123",
            "role": "admin",
        })
        self.assertEqual(response.status_code, 400)

    def test_booking_conflicts_are_rejected_and_state_is_scoped(self):
        self.assertEqual(self.login("student@student.uet.pk", "student").status_code, 200)
        payload = self.booking_payload()
        self.assertEqual(self.client.post("/api/bookings", json=payload).status_code, 201)
        duplicate = self.client.post("/api/bookings", json=payload)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(len(self.client.get("/api/state").get_json()["bookings"]), 1)

    def test_only_lab_assistants_can_verify_student_bookings(self):
        self.login("student@student.uet.pk", "student")
        created = self.client.post("/api/bookings", json=self.booking_payload()).get_json()
        denied = self.client.post("/api/bookings/{}/verify".format(created["id"]))
        self.assertEqual(denied.status_code, 403)

        self.client.post("/api/logout")
        self.assertEqual(self.login("assistant@uet.pk", "assistant").status_code, 200)
        verified = self.client.post("/api/bookings/{}/verify".format(created["id"]))
        self.assertEqual(verified.status_code, 200)

    def test_admin_can_manage_resource_maintenance(self):
        self.login("admin@uet.pk", "admin")
        response = self.client.put("/api/resources/1/maintenance", json={"maintenance": True})
        self.assertEqual(response.status_code, 200)
        state = self.client.get("/api/state").get_json()
        self.assertEqual(state["resources"][0]["status"], "Under Maintenance")

    def test_student_report_and_claim_are_persisted_and_admin_decides(self):
        self.login("student@student.uet.pk", "student")
        report = self.client.post("/api/items", json={
            "title": "Blue water bottle",
            "desc": "A blue bottle with a silver scratch near the cap.",
            "cat": "Personal",
            "kind": "Found",
            "found_at": "Library",
        })
        self.assertEqual(report.status_code, 201)
        item_id = report.get_json()["id"]
        claim = self.client.post("/api/items/{}/claims".format(item_id), json={
            "proof": "The bottle has my initials etched underneath the base.",
        })
        self.assertEqual(claim.status_code, 201)
        student_state = self.client.get("/api/state").get_json()
        item = next(row for row in student_state["items"] if row["id"] == item_id)
        self.assertEqual(item["status"], "Claim_Pending")

        self.client.post("/api/logout")
        self.login("admin@uet.pk", "admin")
        decision = self.client.post(
            "/api/claims/{}/decision".format(claim.get_json()["id"]),
            json={"decision": "Approved"},
        )
        self.assertEqual(decision.status_code, 200)
        state = self.client.get("/api/state").get_json()
        item = next(row for row in state["items"] if row["id"] == item_id)
        self.assertEqual(item["status"], "Resolved")
        self.assertEqual(state["claims"][0]["status"], "Approved")

    def test_health_reports_database_connection(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["status"], "ok")
        index_response = self.client.get("/")
        self.assertEqual(index_response.status_code, 200)
        index_response.close()

    def test_production_requires_a_non_placeholder_secret_key(self):
        with patch.dict(os.environ, {"APP_ENV": "production", "SECRET_KEY": "replace-with-a-random-secret-key"}):
            with self.assertRaisesRegex(RuntimeError, "unique SECRET_KEY"):
                create_app()

    def test_production_requires_distinct_staff_passwords(self):
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "SECRET_KEY": "s" * 48,
            "BOOTSTRAP_ADMIN_PASSWORD": "same-password-123",
            "BOOTSTRAP_ASSISTANT_PASSWORD": "same-password-123",
        }):
            with self.assertRaisesRegex(RuntimeError, "distinct bootstrap passwords"):
                create_app()

    def test_production_always_uses_secure_session_cookies(self):
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "SECRET_KEY": "s" * 48,
            "SESSION_COOKIE_SECURE": "false",
            "BOOTSTRAP_ADMIN_PASSWORD": "admin-password-123",
            "BOOTSTRAP_ASSISTANT_PASSWORD": "assistant-password-456",
        }):
            app = create_app()
        self.assertTrue(app.config["SESSION_COOKIE_SECURE"])


if __name__ == "__main__":
    unittest.main()

"""Comprehensive Phase 2 tests covering all 10 required verification scenarios."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from authentication.auth import (
    authenticate_user,
    create_session_token,
    has_role,
    hash_password,
    register_user,
    reset_password,
    seed_demo_accounts,
    update_user_language,
    verify_password,
    verify_session_token,
)
from database.db import get_connection, init_db
from database.seed_data import seed_demo_healthcare_data
from modules.ui_helpers import IMAGES_DIR, get_logo_data_uri
from services.dashboard_service import (
    get_dashboard_metrics,
    mark_notification_read,
    update_user_working_location,
)
from services.i18n import SUPPORTED_LANGUAGES, dir_attr, is_rtl, t
from services.india_states import INDIA_STATES_AND_UTS


class Phase2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_ashacare.db"
        init_db(self.db_path)
        seed_demo_healthcare_data(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_schema_and_persistence(self) -> None:
        expected_tables = {
            "schema_migrations",
            "locations",
            "users",
            "asha_profiles",
            "family_records",
            "patients",
            "pregnancy_records",
            "antenatal_visits",
            "newborn_records",
            "child_health_records",
            "vaccinations",
            "follow_up_schedules",
            "home_visits",
            "healthcare_facilities",
            "referrals",
            "consultations",
            "notifications",
            "medical_documents",
            "audit_logs",
            "sync_queue",
        }
        with get_connection(self.db_path) as conn:
            found = {
                r["name"]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            patient_count = conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
        self.assertTrue(expected_tables.issubset(found))
        self.assertGreaterEqual(patient_count, 5)
        # Re-running seed must remain idempotent and never duplicate records
        seed_demo_healthcare_data(self.db_path)
        with get_connection(self.db_path) as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"],
                patient_count,
            )

    def test_02_registration_and_duplicate_prevention(self) -> None:
        ok, _, user = register_user(
            full_name="Radha Bai",
            mobile="9876543210",
            email="radha@example.com",
            password="Password123",
            confirm_password="Password123",
            role="asha_worker",
            asha_worker_id="ASHA-KA-MYS-999",
            state="Karnataka",
            district="Mysuru",
            city_town="Nanjangud",
            taluk_block="Nanjangud",
            village_locality="Hullahalli",
            pin_code="571314",
            assigned_phc="Hullahalli PHC",
            db_path=self.db_path,
        )
        self.assertTrue(ok)
        self.assertEqual(user["state"], "Karnataka")

        dup_ok, dup_msg, _ = register_user(
            full_name="Another User",
            mobile="9876543210",
            email="other@example.com",
            password="Password123",
            confirm_password="Password123",
            role="doctor",
            state="Karnataka",
            district="Mysuru",
            db_path=self.db_path,
        )
        self.assertFalse(dup_ok)
        self.assertIn("already exists", dup_msg)

    def test_03_login_and_incorrect_password(self) -> None:
        seed_demo_accounts(self.db_path)
        for ident in ("asha@ashacare.in", "9845011111", "ASHA-KA-MYS-101"):
            ok, _, user = authenticate_user(ident, "DemoUser@2026", db_path=self.db_path)
            self.assertTrue(ok)
            self.assertEqual(user["role"], "asha_worker")

        bad_ok, bad_msg, bad_user = authenticate_user("asha@ashacare.in", "WrongPassword", db_path=self.db_path)
        self.assertFalse(bad_ok)
        self.assertIsNone(bad_user)
        self.assertIn("Incorrect password", bad_msg)

    def test_04_session_token_persistence_and_tamper_rejection(self) -> None:
        ok, _, user = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        self.assertTrue(ok)
        token = create_session_token(user["id"], user["role"])
        restored = verify_session_token(token, db_path=self.db_path)
        self.assertIsNotNone(restored)
        self.assertEqual(restored["email"], "asha@ashacare.in")

        # Tampered token must be rejected
        tampered = token[:-4] + "ffff"
        self.assertIsNone(verify_session_token(tampered, db_path=self.db_path))

    def test_05_role_based_access_helpers(self) -> None:
        _, _, asha = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        _, _, doc = authenticate_user("doctor@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        _, _, admin = authenticate_user("admin@ashacare.in", "DemoUser@2026", db_path=self.db_path)

        self.assertTrue(has_role(asha, ("asha_worker",)))
        self.assertFalse(has_role(asha, ("doctor", "admin")))
        self.assertTrue(has_role(doc, ("doctor", "admin")))
        self.assertTrue(has_role(admin, ("admin",)))
        self.assertFalse(has_role(None, ("asha_worker",)))

    def test_06_dashboard_metrics_and_notifications_from_db(self) -> None:
        _, _, asha = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        metrics = get_dashboard_metrics(asha, db_path=self.db_path)
        self.assertGreaterEqual(metrics["total_patients"], 5)
        self.assertGreaterEqual(metrics["pregnant_women"], 2)
        self.assertGreaterEqual(metrics["newborns_count"], 1)
        self.assertGreaterEqual(metrics["pending_followups"], 1)
        self.assertGreaterEqual(metrics["completed_visits"], 2)
        self.assertGreaterEqual(len(metrics["notifications"]), 3)

        first_notif = metrics["notifications"][0]["id"]
        mark_notification_read(first_notif, db_path=self.db_path)
        updated = get_dashboard_metrics(asha, db_path=self.db_path)
        matched = [n for n in updated["notifications"] if n["id"] == first_notif][0]
        self.assertEqual(matched["is_read"], 1)

    def test_07_location_profile_update(self) -> None:
        _, _, asha = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        ok, _ = update_user_working_location(
            user_id=asha["id"],
            state="Karnataka",
            district="Mysuru",
            city_town="T. Narasipura",
            taluk_block="T. Narasipura",
            village_locality="Sosale",
            pin_code="571124",
            assigned_phc="Sosale PHC",
            db_path=self.db_path,
        )
        self.assertTrue(ok)
        _, _, refreshed = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        self.assertEqual(refreshed["village_locality"], "Sosale")
        self.assertEqual(refreshed["assigned_phc"], "Sosale PHC")

    def test_08_password_reset_and_hashing(self) -> None:
        hashed = hash_password("Secret@123")
        self.assertTrue(verify_password("Secret@123", hashed))
        ok, _ = reset_password("9845011111", "NewPass@2026", "NewPass@2026", db_path=self.db_path)
        self.assertTrue(ok)
        auth_ok, _, _ = authenticate_user("asha@ashacare.in", "NewPass@2026", db_path=self.db_path)
        self.assertTrue(auth_ok)

    def test_09_states_and_assets(self) -> None:
        self.assertEqual(len(INDIA_STATES_AND_UTS), 36)
        for fname in ("logo.png", "hero_asha.png", "asha_voice_care.png", "community_impact.png"):
            self.assertTrue((IMAGES_DIR / fname).exists())
        self.assertTrue(get_logo_data_uri().startswith("data:image/"))

    def test_10_streamlit_phase2_ui_and_navigation_flow(self) -> None:
        import os
        from unittest.mock import patch
        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        with patch.dict(os.environ, {"ASHACARE_DB_PATH": str(self.db_path)}, clear=False):
            at = AppTest.from_file(app_file).run(timeout=20)
            assert not at.exception, f"Landing error: {at.exception}"

            # Unauthorized guard: forcing workspace without user redirects back to login
            at.session_state["current_page"] = "workspace"
            at.run(timeout=20)
            assert not at.exception
            assert at.session_state["current_page"] == "login"

            # Register a real ASHA Worker account via UI -> live DB dashboard
            at.button(key="btn_goto_register").click().run(timeout=20)
            assert not at.exception
            at.text_input(key="reg_name").set_value("Kavya Test")
            at.text_input(key="reg_asha_id").set_value("ASHA-TEST-901")
            at.text_input(key="reg_mobile").set_value("9845099901")
            at.text_input(key="reg_email").set_value("kavya.test@example.com")
            at.text_input(key="reg_pwd").set_value("TestPass@123")
            at.text_input(key="reg_conf_pwd").set_value("TestPass@123")
            at.button(key="btn_register_submit").click().run(timeout=20)
            assert not at.exception, f"Registration/Dashboard error: {at.exception}"
            assert at.session_state["user"]["role"] == "asha_worker"

            # Navigate via Quick Action button
            at.button(key="qa_map").click().run(timeout=20)
            assert not at.exception, f"Nav error: {at.exception}"
            assert at.session_state["workspace_nav_key"] == "nav_map"

            # Sign Out clears user session cleanly
            at.button(key="btn_signout").click().run(timeout=20)
            assert not at.exception
            assert at.session_state["user"] is None
            assert at.session_state["current_page"] == "landing"

    def test_11_language_preference_persistence(self) -> None:
        ok, _, user = register_user(
            full_name="Zainab Begum",
            mobile="9845088888",
            email="zainab@example.com",
            password="Password123",
            confirm_password="Password123",
            role="asha_worker",
            asha_worker_id="ASHA-KA-MYS-888",
            state="Karnataka",
            district="Mysuru",
            preferred_language="Urdu",
            db_path=self.db_path,
        )
        self.assertTrue(ok)
        self.assertEqual(user["preferred_language"], "Urdu")

        ok_upd, _ = update_user_language(user["id"], "Kannada", db_path=self.db_path)
        self.assertTrue(ok_upd)
        _, _, relogin = authenticate_user("zainab@example.com", "Password123", db_path=self.db_path)
        self.assertEqual(relogin["preferred_language"], "Kannada")

    def test_12_five_language_switching_and_urdu_rtl(self) -> None:
        self.assertEqual(SUPPORTED_LANGUAGES, ["English", "Kannada", "Urdu", "Telugu", "Tamil"])
        for lang in SUPPORTED_LANGUAGES:
            self.assertNotEqual(t("hero_headline", lang), "hero_headline")
            self.assertNotEqual(t("nav_overview", lang), "nav_overview")
        self.assertTrue(is_rtl("Urdu"))
        self.assertEqual(dir_attr("Urdu"), "rtl")
        self.assertFalse(is_rtl("Kannada"))
        self.assertEqual(dir_attr("English"), "ltr")

        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        at = AppTest.from_file(app_file).run(timeout=20)
        for lang in SUPPORTED_LANGUAGES:
            at.selectbox(key="landing_lang_sel").select(lang).run(timeout=20)
            assert not at.exception, f"Language switch error for {lang}: {at.exception}"
            assert at.session_state["language"] == lang


if __name__ == "__main__":
    unittest.main()

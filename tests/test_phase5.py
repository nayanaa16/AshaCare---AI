"""Phase 5 unit and UI tests: Patients, Maternal, Child, Vaccination, Follow-ups, Offline Sync."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

from authentication.auth import authenticate_user
from database.db import get_connection, init_db
from database.seed_data import seed_demo_healthcare_data
from services.patient_service import (
    calculate_edd_and_weeks,
    confirm_vaccination,
    delete_patient,
    generate_patient_qr_bytes,
    get_sms_configuration_status,
    list_patients,
    record_anc_visit,
    register_newborn,
    register_patient,
    register_pregnancy,
    sync_pending_records,
)


class Phase5Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_p5.db"
        init_db(self.db_path)
        seed_demo_healthcare_data(self.db_path)
        _, _, self.asha = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        _, _, self.doc = authenticate_user("doctor@ashacare.in", "DemoUser@2026", db_path=self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_patient_registration_duplicate_check_and_qr(self) -> None:
        ok, msg, pat = register_patient(
            {
                "full_name": "Geetha Shivanna",
                "age": 26,
                "gender": "Female",
                "mobile": "9845077777",
                "state": "Karnataka",
                "district": "Mysuru",
                "city_village": "Hullahalli",
                "consent_recorded": True,
            },
            user_id=self.asha["id"],
            db_path=self.db_path,
        )
        self.assertTrue(ok)
        self.assertTrue(pat["patient_uid"].startswith("PAT-"))

        qr = generate_patient_qr_bytes(pat)
        self.assertTrue(qr.startswith(b"\x89PNG"))

        # Duplicate prevented
        dup_ok, dup_msg, _ = register_patient(
            {"full_name": "Geetha Shivanna", "age": 26, "gender": "Female", "mobile": "9845077777", "consent_recorded": True},
            user_id=self.asha["id"],
            db_path=self.db_path,
        )
        self.assertFalse(dup_ok)
        self.assertIn("duplicate", dup_msg.lower())

        # Doctor cannot delete ASHA patient (strict role check)
        del_doc_ok, _ = delete_patient(pat["id"], self.doc, db_path=self.db_path)
        self.assertFalse(del_doc_ok)

    def test_offline_queue_and_idempotent_sync(self) -> None:
        ok, _, _ = register_patient(
            {
                "full_name": "Offline Shanthamma",
                "age": 31,
                "gender": "Female",
                "mobile": "9845066666",
                "state": "Karnataka",
                "district": "Mysuru",
                "city_village": "Debur",
                "consent_recorded": True,
            },
            user_id=self.asha["id"],
            offline_mode=True,
            db_path=self.db_path,
        )
        self.assertTrue(ok)
        synced, failed, _ = sync_pending_records(self.asha["id"], db_path=self.db_path)
        self.assertEqual(synced, 1)
        self.assertEqual(failed, 0)
        # Re-sync does nothing duplicate
        synced2, _, _ = sync_pending_records(self.asha["id"], db_path=self.db_path)
        self.assertEqual(synced2, 0)

    def test_maternal_edd_and_anc_screening_flags(self) -> None:
        lmp = (date.today() - timedelta(weeks=28)).isoformat()
        edd, wk = calculate_edd_and_weeks(lmp)
        self.assertEqual(wk, 28)
        self.assertEqual(edd, (date.fromisoformat(lmp) + timedelta(days=280)).isoformat())

        pats = list_patients(self.asha, search="Lakshmi", db_path=self.db_path)
        ok, _ = register_pregnancy(pats[0]["id"], lmp, "Test history", "Hullahalli PHC", self.asha["id"], db_path=self.db_path)
        self.assertTrue(ok)

        with get_connection(self.db_path) as conn:
            preg_id = conn.execute("SELECT MAX(id) AS id FROM pregnancy_records").fetchone()["id"]
        ok_v, _, flags = record_anc_visit(
            preg_id, date.today().isoformat(), "148/96", 8.5, 58.0, "Swelling noted", "Severe headache",
            user_id=self.asha["id"], db_path=self.db_path
        )
        self.assertTrue(ok_v)
        self.assertEqual(len(flags), 3)

    def test_newborn_and_authorized_vaccination_confirmation(self) -> None:
        pats = list_patients(self.asha, search="Ananya", db_path=self.db_path)
        ok, _ = register_newborn(
            pats[0]["id"], "Baby Meera", date.today().isoformat(), 3.1, "Female", "Hullahalli PHC", "Normal cry",
            user_id=self.asha["id"], db_path=self.db_path
        )
        self.assertTrue(ok)

        with get_connection(self.db_path) as conn:
            vac = conn.execute("SELECT * FROM vaccinations WHERE status = 'Scheduled' ORDER BY id DESC LIMIT 1").fetchone()
        self.assertIsNotNone(vac)

        # Unauthorized role blocked
        unauth_ok, _ = confirm_vaccination(vac["id"], {"id": 999, "role": "guest"}, db_path=self.db_path)
        self.assertFalse(unauth_ok)

        auth_ok, _ = confirm_vaccination(vac["id"], self.asha, db_path=self.db_path)
        self.assertTrue(auth_ok)

    def test_sms_status_truthful(self) -> None:
        from unittest.mock import MagicMock, patch
        import os
        from services.patient_service import send_followup_sms

        with patch.dict(os.environ, {"SMS_PROVIDER": "", "SMS_API_KEY": ""}, clear=False):
            configured, msg = get_sms_configuration_status()
            self.assertFalse(configured)
            self.assertIn("Not Configured", msg)
            ok_unconf, _ = send_followup_sms("9845090001", "Test", self.asha["id"], db_path=self.db_path)
            self.assertFalse(ok_unconf)

        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.headers = {"content-type": "application/json"}
        fake_resp.json.return_value = {"return": True}
        with patch.dict(os.environ, {"SMS_PROVIDER": "fast2sms", "SMS_API_KEY": "test-sms-key"}, clear=False), \
             patch("requests.post", return_value=fake_resp):
            configured2, _ = get_sms_configuration_status()
            self.assertTrue(configured2)
            ok_sent, msg_sent = send_followup_sms("9845090001", "ANC reminder", self.asha["id"], db_path=self.db_path)
            self.assertTrue(ok_sent)
            self.assertIn("Fast2SMS", msg_sent)

    def test_streamlit_patient_module_renders(self) -> None:
        import os
        from unittest.mock import patch
        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        with patch.dict(os.environ, {"ASHACARE_DB_PATH": str(self.db_path)}, clear=False):
            at = AppTest.from_file(app_file).run(timeout=20)
            at.button(key="land_top_login").click().run(timeout=20)
            at.text_input(key="login_identifier").set_value("asha@ashacare.in")
            at.text_input(key="login_password").set_value("DemoUser@2026")
            at.button(key="btn_signin").click().run(timeout=20)
            at.button(key="qa_patients").click().run(timeout=20)
            assert not at.exception, f"Phase 5 page error: {at.exception}"
            assert at.session_state["workspace_nav_key"] == "nav_patients"
            # Click Send SMS on a follow-up and verify the SMS composer panel opens
            sms_btns = [b for b in at.button if b.key and b.key.startswith("fu_sms_")]
            assert len(sms_btns) > 0, "Expected Send SMS button on follow-ups"
            sms_btns[0].click().run(timeout=20)
            assert not at.exception, f"Send SMS composer error: {at.exception}"
            assert at.session_state["sms_compose_fu"] is not None
            at.button(key="btn_sms_cancel").click().run(timeout=20)
            assert at.session_state["sms_compose_fu"] is None


if __name__ == "__main__":
    unittest.main()

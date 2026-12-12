"""Phase 7 unit and UI tests: Smart Insights, Branded PDF/CSV Reports, Doctor & Admin Portals."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from authentication.auth import authenticate_user
from database.db import init_db
from database.seed_data import seed_demo_healthcare_data
from services.insights_service import generate_smart_insights, summarize_patient_history
from services.patient_service import list_patients
from services.pdf_service import (
    REPORT_TYPES,
    generate_branded_pdf_bytes,
    generate_csv_bytes,
    get_report_dataframe,
)


class Phase7Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_p7.db"
        init_db(self.db_path)
        seed_demo_healthcare_data(self.db_path)
        _, _, self.asha = authenticate_user("asha@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        _, _, self.doc = authenticate_user("doctor@ashacare.in", "DemoUser@2026", db_path=self.db_path)
        _, _, self.admin = authenticate_user("admin@ashacare.in", "DemoUser@2026", db_path=self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_explainable_smart_insights(self) -> None:
        ins = generate_smart_insights(self.asha, db_path=self.db_path)
        self.assertTrue(len(ins["alerts"]) >= 3)
        for alert in ins["alerts"]:
            self.assertIn("Rule Trigger:", alert["explanation"])
        self.assertTrue(len(ins["village_stats"]) >= 1)
        self.assertTrue(len(ins["asha_activity"]) >= 1)

        pats = list_patients(self.asha, db_path=self.db_path)
        summary = summarize_patient_history(pats[0]["id"], db_path=self.db_path)
        self.assertIn("Patient Summary", summary)

    def test_all_seven_pdf_and_csv_reports(self) -> None:
        for rtype in REPORT_TYPES:
            df = get_report_dataframe(rtype, self.admin, db_path=self.db_path)
            pdf_bytes = generate_branded_pdf_bytes(rtype, df, self.admin, db_path=self.db_path)
            csv_bytes = generate_csv_bytes(df, self.admin, rtype, db_path=self.db_path)
            self.assertTrue(pdf_bytes.startswith(b"%PDF"), f"Invalid PDF for {rtype}")
            self.assertGreater(len(csv_bytes), 5)

        # Unauthorized export blocked
        with self.assertRaises(PermissionError):
            df = get_report_dataframe("Patient Health Report", self.asha, db_path=self.db_path)
            generate_branded_pdf_bytes("Patient Health Report", df, {"role": "guest"}, db_path=self.db_path)

    def test_streamlit_insights_doctor_and_admin_portals(self) -> None:
        import os
        from unittest.mock import patch
        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        with patch.dict(os.environ, {"ASHACARE_DB_PATH": str(self.db_path)}, clear=False):
            at = AppTest.from_file(app_file).run(timeout=20)
            at.button(key="land_top_login").click().run(timeout=20)
            at.text_input(key="login_identifier").set_value("admin@ashacare.in")
            at.text_input(key="login_password").set_value("DemoUser@2026")
            at.button(key="btn_signin").click().run(timeout=20)
            assert not at.exception
            at.button(key="qa_reports").click().run(timeout=20)
            assert not at.exception, f"Insights/Reports error: {at.exception}"
            assert at.session_state["workspace_nav_key"] == "nav_insights"

            at.session_state["workspace_nav_target"] = "nav_map"
            at.run(timeout=20)
            assert not at.exception, f"Admin map error: {at.exception}"
            at.session_state["workspace_nav_target"] = "nav_portal"
            at.run(timeout=20)
            assert not at.exception, f"Admin portal error: {at.exception}"

            at.button(key="btn_signout").click().run(timeout=20)
            at.button(key="land_top_login").click().run(timeout=20)
            at.text_input(key="login_identifier").set_value("doctor@ashacare.in")
            at.text_input(key="login_password").set_value("DemoUser@2026")
            at.button(key="btn_signin").click().run(timeout=20)
            at.button(key="qa_portal").click().run(timeout=20)
            assert not at.exception, f"Doctor portal error: {at.exception}"
            assert at.session_state["workspace_nav_key"] == "nav_portal"


if __name__ == "__main__":
    unittest.main()

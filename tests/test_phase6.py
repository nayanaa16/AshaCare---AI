"""Phase 6 unit and UI tests: 5-Language Gemini AI Assistant & Voice Assistant."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from services.gemini_service import ask_gemini_health_assistant, detect_script_language
from services.i18n import SPEECH_LANG_CODES, SUPPORTED_LANGUAGES
from services.speech_service import build_web_speech_widget_html, detect_voice_intent


class Phase6Tests(unittest.TestCase):
    def test_five_language_fallback_and_location_awareness(self) -> None:
        user = {
            "state": "Karnataka",
            "district": "Mysuru",
            "village_locality": "Hullahalli",
            "assigned_phc": "Hullahalli Primary Health Centre",
        }
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            for lang in SUPPORTED_LANGUAGES:
                res_preg = ask_gemini_health_assistant("What precautions should a pregnant woman take?", language=lang, user=user)
                self.assertEqual(res_preg["source"], "rule_based_fallback")
                self.assertTrue(len(res_preg["reply"]) > 30, f"Empty reply for {lang}")

                res_loc = ask_gemini_health_assistant("Where is my assigned PHC?", language=lang, user=user)
                self.assertIn("Hullahalli Primary Health Centre", res_loc["reply"])

        self.assertEqual(detect_script_language("ಗರ್ಭಿಣಿ ಆರೈಕೆ"), "Kannada")
        self.assertEqual(detect_script_language("حاملہ خواتین"), "Urdu")
        self.assertEqual(detect_script_language("గర్భిణీ సంరక్షణ"), "Telugu")
        self.assertEqual(detect_script_language("கர்ப்பிணி பராமரிப்பு"), "Tamil")

    def test_gemini_quota_and_key_error_graceful_fallback(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "fake-key-for-test"}, clear=False):
            mock_client = MagicMock()
            mock_client.models.generate_content.side_effect = RuntimeError("429 ResourceExhausted quota")
            with patch("google.genai.Client", return_value=mock_client):
                res = ask_gemini_health_assistant("Tell me about government schemes", language="Urdu")
                self.assertEqual(res["source"], "rule_based_fallback")
                self.assertIn("quota", res["status_note"].lower())
                self.assertIn("JSY", res["reply"])

    def test_gemini_live_mock_success(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": "secret-test-key"}, clear=False):
            mock_client = MagicMock()
            mock_resp = MagicMock()
            mock_resp.text = "Complete 4 ANC visits and consult your PHC Medical Officer."
            mock_client.models.generate_content.return_value = mock_resp
            with patch("google.genai.Client", return_value=mock_client):
                res = ask_gemini_health_assistant("Importance of ANC?", language="Tamil")
                self.assertTrue(res["source"].startswith("gemini"))
                self.assertNotIn("secret-test-key", res["reply"])

    def test_five_language_voice_intent_detection(self) -> None:
        self.assertEqual(detect_voice_intent("ಹೊಸ ರೋಗಿಯನ್ನು ನೋಂದಾಯಿಸಬೇಕು.")[0], "register_patient")
        self.assertEqual(detect_voice_intent("نیا مریض رجسٹر کریں")[0], "register_patient")
        self.assertEqual(detect_voice_intent("కొత్త రోగి నమోదు చేయండి")[0], "register_patient")
        self.assertEqual(detect_voice_intent("புதிய நோயாளி பதிவு செய்க")[0], "register_patient")
        self.assertEqual(detect_voice_intent("ರೋಗಿ ಹುಡುಕಿ Lakshmi"), ("search_patient", "Lakshmi"))
        self.assertEqual(detect_voice_intent("Open Hospital Locator"), ("navigate", "nav_hospitals"))

    def test_web_speech_widget_all_five_codes(self) -> None:
        for lang, code in SPEECH_LANG_CODES.items():
            html = build_web_speech_widget_html(code, "Test", auto_speak=False)
            self.assertIn(code, html)
            if lang == "Urdu":
                self.assertIn("direction:rtl", html)

    def test_streamlit_ai_voice_page_renders_and_converses(self) -> None:
        import tempfile
        from authentication.auth import register_user
        from database.db import init_db
        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        with tempfile.TemporaryDirectory() as tmp:
            dbp = Path(tmp) / "p6_ui.db"
            init_db(dbp)
            register_user("Voice Tester", "9845011123", "voice@test.in", "Pass@123", "Pass@123", "asha_worker", "ASHA-P6-1", "Karnataka", "Mysuru", db_path=dbp)
            with patch.dict(os.environ, {"ASHACARE_DB_PATH": str(dbp)}, clear=False):
                at = AppTest.from_file(app_file).run(timeout=20)
                at.button(key="land_top_login").click().run(timeout=20)
                at.text_input(key="login_identifier").set_value("voice@test.in")
                at.text_input(key="login_password").set_value("Pass@123")
                at.button(key="btn_signin").click().run(timeout=20)
                at.button(key="qa_voice").click().run(timeout=20)
                assert not at.exception, f"Phase 6 page error: {at.exception}"
                assert at.session_state["workspace_nav_key"] == "nav_ai_voice"
                at.button(key="v_ex_0").click().run(timeout=20)
                assert not at.exception
                assert at.session_state["voice_reg_flow"]["active"] is True


if __name__ == "__main__":
    unittest.main()

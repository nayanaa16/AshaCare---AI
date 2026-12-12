"""Phase 4 unit and UI tests: Government Hospital, PHC & CHC Overpass Locator."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from database.db import init_db
from services.hospital_locator_service import (
    classify_facility,
    fetch_nearby_government_facilities,
    haversine_km,
)


class Phase4Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_p4.db"
        init_db(self.db_path)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_strict_government_ownership_classification(self) -> None:
        ftype1, is_gov1, _ = classify_facility({"name": "Hullahalli Primary Health Centre", "amenity": "clinic"})
        self.assertEqual(ftype1, "Primary Health Centre (PHC)")
        self.assertTrue(is_gov1)

        ftype2, is_gov2, _ = classify_facility({"name": "Nanjangud Taluk Hospital", "operator:type": "government"})
        self.assertEqual(ftype2, "District / Sub-District Hospital")
        self.assertTrue(is_gov2)

        # Private / untagged facility must NOT be labeled government-owned
        ftype3, is_gov3, _ = classify_facility({"name": "Sunrise Care Hospital", "amenity": "hospital"})
        self.assertFalse(is_gov3)
        self.assertIn("Unverified", ftype3)

    def test_haversine_distance(self) -> None:
        dist = haversine_km(12.2958, 76.6394, 12.1190, 76.6800)  # Mysuru to Nanjangud ~20 km
        self.assertTrue(15.0 < dist < 25.0)

    def test_overpass_live_mock_caching_and_offline_fallback(self) -> None:
        sample_overpass = {
            "elements": [
                {
                    "type": "node",
                    "id": 101,
                    "lat": 12.105,
                    "lon": 76.560,
                    "tags": {
                        "name": "Hullahalli PHC",
                        "amenity": "clinic",
                        "operator:type": "government",
                        "addr:district": "Mysuru",
                        "addr:state": "Karnataka",
                    },
                },
                {
                    "type": "node",
                    "id": 102,
                    "lat": 12.110,
                    "lon": 76.565,
                    "tags": {
                        "name": "Private City Clinic",
                        "amenity": "clinic",
                    },
                },
            ]
        }
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = sample_overpass

        with patch("services.hospital_locator_service.requests.post", return_value=fake_resp):
            res = fetch_nearby_government_facilities(
                12.1008, 76.5572, radius_km=25, fallback_state="Karnataka", fallback_district="Mysuru", db_path=self.db_path
            )
            self.assertEqual(res["source_mode"], "live")
            self.assertEqual(len(res["facilities"]), 1)
            self.assertEqual(res["facilities"][0]["name"], "Hullahalli PHC")
            self.assertEqual(res["facilities"][0]["phone"], "Not verified in OpenStreetMap")

        # Offline fallback returns cached verified facility, still excluding untagged private one
        with patch("services.hospital_locator_service.requests.post", side_effect=OSError("No network")), \
             patch("services.hospital_locator_service.requests.get", side_effect=OSError("No network")):
            cached_res = fetch_nearby_government_facilities(
                12.1008, 76.5572, radius_km=25, db_path=self.db_path
            )
            self.assertEqual(cached_res["source_mode"], "cached")
            self.assertEqual(len(cached_res["facilities"]), 1)

    def test_overpass_error_json_skips_to_mirror_and_nominatim_fallback(self) -> None:
        err_resp = MagicMock()
        err_resp.status_code = 200
        err_resp.text = '{"error": "banned"}'
        err_resp.json.return_value = {"error": "banned"}

        nom_resp = MagicMock()
        nom_resp.status_code = 200
        nom_resp.text = '[{"osm_type":"node","osm_id":9001,"lat":"15.14","lon":"76.92","name":"Ballari District Hospital","type":"hospital","address":{"state":"Karnataka","state_district":"Ballari"},"extratags":{"operator:type":"government"}}]'
        nom_resp.json.return_value = [
            {
                "osm_type": "node",
                "osm_id": 9001,
                "lat": "15.14",
                "lon": "76.92",
                "name": "Ballari District Hospital",
                "type": "hospital",
                "address": {"state": "Karnataka", "state_district": "Ballari"},
                "extratags": {"operator:type": "government"},
            }
        ]

        with patch("services.hospital_locator_service.requests.post", return_value=err_resp), \
             patch("services.hospital_locator_service.requests.get", return_value=nom_resp):
            res = fetch_nearby_government_facilities(
                15.1394, 76.9214, radius_km=25, fallback_state="Karnataka", fallback_district="Ballari", db_path=self.db_path
            )
            self.assertEqual(res["source_mode"], "live")
            self.assertGreaterEqual(len(res["facilities"]), 1)
            self.assertEqual(res["facilities"][0]["name"], "Ballari District Hospital")

    def test_streamlit_hospital_locator_renders(self) -> None:
        import os
        from authentication.auth import register_user
        register_user("Hosp Tester", "9845011122", "hosp@test.in", "Pass@123", "Pass@123", "asha_worker", "ASHA-P4-1", "Karnataka", "Mysuru", db_path=self.db_path)
        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        with patch.dict(os.environ, {"ASHACARE_DB_PATH": str(self.db_path)}, clear=False), \
             patch("services.hospital_locator_service.requests.post", side_effect=OSError("Offline test")), \
             patch("services.hospital_locator_service.requests.get", side_effect=OSError("Offline test")), \
             patch("services.geocoding_service.requests.get", side_effect=OSError("Offline test")):
            at = AppTest.from_file(app_file).run(timeout=20)
            at.button(key="land_top_login").click().run(timeout=20)
            at.text_input(key="login_identifier").set_value("hosp@test.in")
            at.text_input(key="login_password").set_value("Pass@123")
            at.button(key="btn_signin").click().run(timeout=20)
            at.button(key="qa_hosp").click().run(timeout=20)
            assert not at.exception, f"Phase 4 page error: {at.exception}"
            assert at.session_state["workspace_nav_key"] == "nav_hospitals"


if __name__ == "__main__":
    unittest.main()

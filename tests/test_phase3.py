"""Phase 3 unit and UI tests: India Location Hierarchy, Geocoding, and Leaflet Map."""

from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from services.geocoding_service import geocode_india_query
from services.location_service import (
    get_all_states,
    get_districts_for_state,
    get_reference_coordinates,
    get_sublocations_for_district,
    search_india_locations,
)
from services.map_service import build_leaflet_map_html


class Phase3Tests(unittest.TestCase):
    def test_india_hierarchy_and_fuzzy_spelling(self) -> None:
        states = get_all_states()
        self.assertEqual(len(states), 36)
        # Fuzzy match for typo "Karnatka"
        dists = get_districts_for_state("Karnatka")
        self.assertIn("Mysuru", dists)
        sub = get_sublocations_for_district("Mysuru")
        self.assertIn("Nanjangud", sub["cities"])
        self.assertIn("Hullahalli", sub["villages"])

    def test_location_search(self) -> None:
        hits = search_india_locations("Hullahalli")
        self.assertTrue(any("Hullahalli" in h["label"] for h in hits))
        typo_hits = search_india_locations("Mysur")
        self.assertTrue(len(typo_hits) > 0)

    def test_reference_coordinates_not_fake_gps(self) -> None:
        lat, lon, src = get_reference_coordinates(state="Karnataka", district="Mysuru", village_locality="Hullahalli")
        self.assertAlmostEqual(lat, 12.1008, places=3)
        self.assertIn("Reference", src)

    def test_geocoding_live_mock_and_fallback(self) -> None:
        geocode_india_query.cache_clear()
        fake_resp = MagicMock()
        fake_resp.status_code = 200
        fake_resp.json.return_value = [
            {"lat": "12.119", "lon": "76.680", "display_name": "Nanjangud, Mysuru, Karnataka, India"}
        ]
        with patch("services.geocoding_service.requests.get", return_value=fake_resp):
            res = geocode_india_query("Nanjangud", state="Karnataka", district="Mysuru")
            self.assertTrue(res["verified"])
            self.assertAlmostEqual(res["lat"], 12.119, places=3)

        geocode_india_query.cache_clear()
        with patch("services.geocoding_service.requests.get", side_effect=OSError("Offline")):
            fb = geocode_india_query("Hullahalli", state="Karnataka", district="Mysuru", village_locality="Hullahalli")
            self.assertFalse(fb["verified"])
            self.assertIn("Fallback", fb["source"])

    def test_leaflet_html_generation(self) -> None:
        html = build_leaflet_map_html(
            12.1008,
            76.5572,
            zoom=13,
            selected_label="Hullahalli",
            markers=[{"lat": 12.11, "lon": 76.56, "popup": "PHC", "color": "#F2A541"}],
        )
        self.assertIn("leaflet", html.lower())
        self.assertIn("Use My Current Location", html)
        self.assertIn("navigator.geolocation.getCurrentPosition", html)
        self.assertIn("Hullahalli", html)

    def test_streamlit_location_and_map_page_renders(self) -> None:
        import os
        import tempfile
        from authentication.auth import register_user
        from database.db import init_db
        app_file = str(Path(__file__).resolve().parent.parent / "app.py")
        with tempfile.TemporaryDirectory() as tmp:
            dbp = Path(tmp) / "p3_ui.db"
            init_db(dbp)
            register_user("Map Tester", "9845011121", "map@test.in", "Pass@123", "Pass@123", "asha_worker", "ASHA-P3-1", "Karnataka", "Mysuru", db_path=dbp)
            with patch.dict(os.environ, {"ASHACARE_DB_PATH": str(dbp)}, clear=False):
                at = AppTest.from_file(app_file).run(timeout=20)
                at.button(key="land_top_login").click().run(timeout=20)
                at.text_input(key="login_identifier").set_value("map@test.in")
                at.text_input(key="login_password").set_value("Pass@123")
                at.button(key="btn_signin").click().run(timeout=20)
                at.button(key="qa_map").click().run(timeout=20)
                assert not at.exception, f"Phase 3 page error: {at.exception}"
                assert at.session_state["workspace_nav_key"] == "nav_map"


if __name__ == "__main__":
    unittest.main()

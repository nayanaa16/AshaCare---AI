"""OpenStreetMap Nominatim geocoding service with caching and offline fallback."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import requests

from services.location_service import get_reference_coordinates

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "AshaCareAI/1.0 (+https://github.com/nayanaa16/AshaCare---AI; community-health-geocoder)"


@lru_cache(maxsize=256)
def geocode_india_query(
    query: str,
    state: str = "",
    district: str = "",
    city_town: str = "",
    village_locality: str = "",
) -> dict[str, Any]:
    """Geocode an Indian location query via Nominatim, falling back gracefully if offline."""
    search_parts = [p.strip() for p in [query, village_locality, city_town, district, state, "India"] if p and p.strip()]
    full_query = ", ".join(dict.fromkeys(search_parts))

    if full_query:
        try:
            resp = requests.get(
                NOMINATIM_URL,
                params={"q": full_query, "format": "json", "limit": 1, "countrycodes": "in"},
                headers={"User-Agent": USER_AGENT},
                timeout=6,
            )
            if resp.status_code == 200:
                items = resp.json()
                if items:
                    top = items[0]
                    return {
                        "lat": float(top["lat"]),
                        "lon": float(top["lon"]),
                        "display_name": top.get("display_name", full_query),
                        "source": "OpenStreetMap Nominatim Geocoder",
                        "verified": True,
                    }
        except Exception:
            pass

    lat, lon, ref_source = get_reference_coordinates(
        state=state,
        district=district,
        city_town=city_town,
        village_locality=village_locality,
    )
    return {
        "lat": lat,
        "lon": lon,
        "display_name": full_query or "India",
        "source": f"{ref_source} (Offline / Fallback Centroid)",
        "verified": False,
    }

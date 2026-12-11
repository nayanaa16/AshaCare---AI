"""Government Hospital, PHC, and CHC discovery via OpenStreetMap Overpass API with strict verification."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import requests

from database.db import get_connection, utc_now

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

FACILITY_CATEGORIES = [
    "Primary Health Centre (PHC)",
    "Community Health Centre (CHC)",
    "District / Sub-District Hospital",
    "Government Maternity Hospital",
    "Government Hospital",
    "Government Clinic / Health Post",
    "Other Mapped Public Facility",
]

PUBLIC_KEYWORDS = (
    "primary health centre",
    "primary health center",
    "phc",
    "community health centre",
    "community health center",
    "chc",
    "government hospital",
    "govt hospital",
    "govt.",
    "district hospital",
    "sub-district hospital",
    "taluk hospital",
    "general hospital",
    "civil hospital",
    "maternity hospital",
    "government maternity",
    "esic",
    "cghs",
    "municipal",
    "ayushman arogya",
    "sub centre",
    "sub-centre",
    "urban health centre",
    "uhc",
    "state hospital",
)


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def classify_facility(tags: dict[str, str]) -> tuple[str, bool, str]:
    """Classify an OSM healthcare node/way and strictly verify public/government ownership."""
    name = (tags.get("name") or "").strip()
    name_l = name.lower()
    operator = (tags.get("operator") or "").strip().lower()
    op_type = (tags.get("operator:type") or "").strip().lower()
    ownership = (tags.get("ownership") or "").strip().lower()
    amenity = (tags.get("amenity") or "").strip().lower()
    healthcare = (tags.get("healthcare") or "").strip().lower()

    is_gov_tag = op_type in ("government", "public") or ownership in (
        "government",
        "public",
        "state",
        "national",
        "municipal",
    )
    has_gov_keyword = any(kw in name_l or kw in operator for kw in PUBLIC_KEYWORDS)
    is_verified_gov = is_gov_tag or has_gov_keyword

    if not is_verified_gov:
        return "Unverified Ownership Facility (OSM)", False, "Ownership not specified as government in OpenStreetMap"

    ownership_note = (
        f"OSM tag operator:type={op_type or ownership}"
        if is_gov_tag
        else "Public facility naming indicator in OSM (operator/name)"
    )

    if "primary health" in name_l or "phc" in name_l or healthcare == "health_post":
        return "Primary Health Centre (PHC)", True, ownership_note
    if "community health" in name_l or "chc" in name_l:
        return "Community Health Centre (CHC)", True, ownership_note
    if "maternity" in name_l:
        return "Government Maternity Hospital", True, ownership_note
    if any(k in name_l for k in ("district hospital", "sub-district", "taluk hospital", "general hospital", "civil hospital")):
        return "District / Sub-District Hospital", True, ownership_note
    if amenity == "hospital" or healthcare == "hospital":
        return "Government Hospital", True, ownership_note
    if amenity in ("clinic", "doctors") or healthcare in ("clinic", "centre"):
        return "Government Clinic / Health Post", True, ownership_note
    return "Other Mapped Public Facility", True, ownership_note


def _format_address(tags: dict[str, str], fallback_state: str, fallback_district: str) -> tuple[str, str, str, str]:
    parts = [
        tags.get("addr:housenumber", ""),
        tags.get("addr:street", ""),
        tags.get("addr:subdistrict", "") or tags.get("addr:block", ""),
        tags.get("addr:city", "") or tags.get("addr:town", "") or tags.get("addr:village", ""),
        tags.get("addr:district", "") or fallback_district,
        tags.get("addr:state", "") or fallback_state,
        tags.get("addr:postcode", ""),
    ]
    addr = ", ".join(p.strip() for p in parts if p and p.strip())
    city_loc = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or ""
    district = tags.get("addr:district") or fallback_district
    state = tags.get("addr:state") or fallback_state
    return (addr or "Address incomplete in OpenStreetMap"), state, district, city_loc


def _cache_facilities(items: list[dict[str, Any]], db_path: str | Path | None = None) -> None:
    if not items:
        return
    now = utc_now()
    with get_connection(db_path) as conn:
        for f in items:
            existing = conn.execute(
                "SELECT id FROM healthcare_facilities WHERE osm_id = ?",
                (f["osm_id"],),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE healthcare_facilities
                    SET name = ?, facility_type = ?, ownership = ?, address = ?,
                        state = ?, district = ?, city_locality = ?, latitude = ?,
                        longitude = ?, phone = ?, website = ?, verified = ?, cached_at = ?
                    WHERE id = ?
                    """,
                    (
                        f["name"], f["facility_type"], f["ownership_note"], f["address"],
                        f["state"], f["district"], f["city_locality"], f["latitude"],
                        f["longitude"], f["phone"], f["website"], int(f["is_government_verified"]),
                        now, existing["id"],
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO healthcare_facilities (
                        osm_id, name, facility_type, ownership, address,
                        state, district, city_locality, latitude, longitude,
                        phone, website, data_source, verified, cached_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f["osm_id"], f["name"], f["facility_type"], f["ownership_note"], f["address"],
                        f["state"], f["district"], f["city_locality"], f["latitude"], f["longitude"],
                        f["phone"], f["website"], f["data_source"], int(f["is_government_verified"]), now,
                    ),
                )


def _load_cached_facilities(
    center_lat: float,
    center_lon: float,
    radius_km: float,
    include_unverified: bool = False,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM healthcare_facilities").fetchall()
    results: list[dict[str, Any]] = []
    for r in rows:
        if r["latitude"] is None or r["longitude"] is None:
            continue
        is_gov = bool(r["verified"])
        if not include_unverified and not is_gov:
            continue
        dist = haversine_km(center_lat, center_lon, float(r["latitude"]), float(r["longitude"]))
        if dist <= radius_km:
            results.append(
                {
                    "osm_id": r["osm_id"] or f"cache-{r['id']}",
                    "name": r["name"],
                    "facility_type": r["facility_type"],
                    "is_government_verified": is_gov,
                    "ownership_note": r["ownership"] or "Cached OSM record",
                    "address": r["address"],
                    "state": r["state"],
                    "district": r["district"],
                    "city_locality": r["city_locality"],
                    "latitude": float(r["latitude"]),
                    "longitude": float(r["longitude"]),
                    "distance_km": round(dist, 2),
                    "phone": r["phone"] or "Not verified in OpenStreetMap",
                    "website": r["website"] or "",
                    "data_source": f"{r['data_source']} (Cached)",
                }
            )
    results.sort(key=lambda x: x["distance_km"])
    return results


def fetch_nearby_government_facilities(
    center_lat: float,
    center_lon: float,
    radius_km: float = 25.0,
    fallback_state: str = "",
    fallback_district: str = "",
    include_unverified: bool = False,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Query Overpass API for healthcare facilities around coordinates; fall back to cached OSM rows if offline."""
    radius_m = int(min(max(radius_km, 1), 100) * 1000)
    query = f"""
    [out:json][timeout:18];
    (
      node["amenity"~"hospital|clinic|doctors|health_post"](around:{radius_m},{center_lat},{center_lon});
      way["amenity"~"hospital|clinic|doctors|health_post"](around:{radius_m},{center_lat},{center_lon});
      node["healthcare"~"hospital|clinic|centre|health_post"](around:{radius_m},{center_lat},{center_lon});
      way["healthcare"~"hospital|clinic|centre|health_post"](around:{radius_m},{center_lat},{center_lon});
    );
    out center 150;
    """

    elements: list[dict[str, Any]] | None = None
    last_error = ""
    for endpoint in OVERPASS_URLS:
        try:
            resp = requests.post(
                endpoint,
                data={"data": query},
                headers={"User-Agent": "AshaCareAI-Hackathon/1.0"},
                timeout=18,
            )
            if resp.status_code == 200:
                elements = resp.json().get("elements", [])
                break
            last_error = f"HTTP {resp.status_code} from Overpass API"
        except Exception as exc:
            last_error = str(exc)

    if elements is None:
        cached = _load_cached_facilities(
            center_lat,
            center_lon,
            radius_km,
            include_unverified=include_unverified,
            db_path=db_path,
        )
        return {
            "facilities": cached,
            "source_mode": "cached" if cached else "unavailable",
            "message": (
                f"Live Overpass API unreachable ({last_error}). Showing {len(cached)} previously cached OpenStreetMap facilities."
                if cached
                else f"Live Overpass API unreachable ({last_error}) and no cached facilities exist within {radius_km} km. Connect to the internet or try another location."
            ),
        }

    parsed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for el in elements:
        tags = el.get("tags") or {}
        name = (tags.get("name") or tags.get("name:en") or "").strip()
        if not name:
            continue
        lat = el.get("lat") if el.get("lat") is not None else (el.get("center") or {}).get("lat")
        lon = el.get("lon") if el.get("lon") is not None else (el.get("center") or {}).get("lon")
        if lat is None or lon is None:
            continue

        osm_id = f"{el.get('type', 'node')}/{el.get('id')}"
        if osm_id in seen_ids:
            continue
        seen_ids.add(osm_id)

        fac_type, is_gov, own_note = classify_facility(tags)
        addr, st_name, dist_name, city_loc = _format_address(tags, fallback_state, fallback_district)
        phone = (tags.get("phone") or tags.get("contact:phone") or "").strip()
        website = (tags.get("website") or tags.get("contact:website") or "").strip()
        dist_km = round(haversine_km(center_lat, center_lon, float(lat), float(lon)), 2)

        parsed.append(
            {
                "osm_id": osm_id,
                "name": name,
                "facility_type": fac_type,
                "is_government_verified": is_gov,
                "ownership_note": own_note,
                "address": addr,
                "state": st_name,
                "district": dist_name,
                "city_locality": city_loc or "Not tagged",
                "latitude": float(lat),
                "longitude": float(lon),
                "distance_km": dist_km,
                "phone": phone if phone else "Not verified in OpenStreetMap",
                "website": website,
                "data_source": "OpenStreetMap / Overpass API",
            }
        )

    _cache_facilities(parsed, db_path=db_path)

    filtered = [f for f in parsed if include_unverified or f["is_government_verified"]]
    filtered.sort(key=lambda x: x["distance_km"])

    return {
        "facilities": filtered,
        "source_mode": "live",
        "message": f"Retrieved {len(filtered)} matching facilities from OpenStreetMap Overpass API within {radius_km} km.",
    }

"""India-wide administrative location service, fuzzy lookup, and coordinate centroids."""

from __future__ import annotations

import difflib
from typing import Any

from services.india_states import INDIA_STATES_AND_UTS

# Verified reference centroids (approximate administrative centres) for all 36 States/UTs
STATE_CENTROIDS: dict[str, tuple[float, float]] = {
    "Andhra Pradesh": (15.9129, 79.7400),
    "Arunachal Pradesh": (28.2180, 94.7278),
    "Assam": (26.2006, 92.9376),
    "Bihar": (25.0961, 85.3131),
    "Chhattisgarh": (21.2787, 81.8661),
    "Goa": (15.2993, 74.1240),
    "Gujarat": (22.2587, 71.1924),
    "Haryana": (29.0588, 76.0856),
    "Himachal Pradesh": (31.1048, 77.1734),
    "Jharkhand": (23.6102, 85.2799),
    "Karnataka": (15.3173, 75.7139),
    "Kerala": (10.8505, 76.2711),
    "Madhya Pradesh": (22.9734, 78.6569),
    "Maharashtra": (19.7515, 75.7139),
    "Manipur": (24.6637, 93.9063),
    "Meghalaya": (25.4670, 91.3662),
    "Mizoram": (23.1645, 92.9376),
    "Nagaland": (26.1584, 94.5624),
    "Odisha": (20.9517, 85.0985),
    "Punjab": (31.1471, 75.3412),
    "Rajasthan": (27.0238, 74.2179),
    "Sikkim": (27.5330, 88.5122),
    "Tamil Nadu": (11.1271, 78.6569),
    "Telangana": (18.1124, 79.0193),
    "Tripura": (23.9408, 91.9882),
    "Uttar Pradesh": (26.8467, 80.9462),
    "Uttarakhand": (30.0668, 79.0193),
    "West Bengal": (22.9868, 87.8550),
    "Andaman and Nicobar Islands": (11.7401, 92.6586),
    "Chandigarh": (30.7333, 76.7794),
    "Dadra and Nagar Haveli and Daman and Diu": (20.3974, 72.8328),
    "Delhi": (28.7041, 77.1025),
    "Jammu and Kashmir": (33.7782, 76.5762),
    "Ladakh": (34.1526, 77.5771),
    "Lakshadweep": (10.5667, 72.6417),
    "Puducherry": (11.9416, 79.8083),
}

# Detailed Karnataka & key district -> taluks/cities/villages + coordinates
DISTRICT_DETAILS: dict[str, dict[str, Any]] = {
    "Mysuru": {
        "coords": (12.2958, 76.6394),
        "cities": ["Mysuru", "Nanjangud", "Hunsur", "T. Narasipura", "K.R. Nagar", "Periyapatna", "H.D. Kote"],
        "taluks": ["Mysuru", "Nanjangud", "Hunsur", "T. Narasipura", "Krishnarajanagara", "Periyapatna", "Heggadadevankote", "Saragur", "Saligrama"],
        "villages": ["Hullahalli", "Debur", "Sosale", "Bannur", "Yelwal", "Jayapura", "Biligere", "Badanavalu"],
    },
    "Bengaluru Urban": {
        "coords": (12.9716, 77.5946),
        "cities": ["Bengaluru", "Yelahanka", "Kengeri", "KR Puram", "Anekal"],
        "taluks": ["Bengaluru North", "Bengaluru South", "Bengaluru East", "Yelahanka", "Anekal"],
        "villages": ["Hesaraghatta", "Attibele", "Jigani", "Varthur", "Dasarahalli"],
    },
    "Bengaluru Rural": {
        "coords": (13.2846, 77.6078),
        "cities": ["Devanahalli", "Doddaballapura", "Hoskote", "Nelamangala"],
        "taluks": ["Devanahalli", "Doddaballapura", "Hoskote", "Nelamangala"],
        "villages": ["Vijayapura", "Nandagudi", "Sulebele", "Thyamagondlu"],
    },
    "Mandya": {
        "coords": (12.5218, 76.8951),
        "cities": ["Mandya", "Maddur", "Malavalli", "Pandavapura", "Srirangapatna", "Krishnarajpet", "Nagamangala"],
        "taluks": ["Mandya", "Maddur", "Malavalli", "Pandavapura", "Srirangapatna", "K.R. Pet", "Nagamangala"],
        "villages": ["Kirugavalu", "Koppa", "Melukote", "Bellur", "Shivalli"],
    },
    "Belagavi": {
        "coords": (15.8497, 74.4977),
        "cities": ["Belagavi", "Gokak", "Athani", "Bailhongal", "Chikkodi", "Saundatti"],
        "taluks": ["Belagavi", "Gokak", "Athani", "Bailhongal", "Chikkodi", "Khanapur", "Ramdurg", "Raibag"],
        "villages": ["Sambra", "Yaragatti", "Mudalagi", "Nippani", "Kittur"],
    },
    "Dakshina Kannada": {
        "coords": (12.9141, 74.8560),
        "cities": ["Mangaluru", "Bantwal", "Puttur", "Belthangady", "Sullia", "Moodabidri"],
        "taluks": ["Mangaluru", "Bantwal", "Puttur", "Belthangady", "Sullia", "Moodabidri", "Kadaba"],
        "villages": ["Uppinangady", "Vitla", "Kinnigoli", "Subramanya", "Bajpe"],
    },
    "Kalaburagi": {
        "coords": (17.3297, 76.8343),
        "cities": ["Kalaburagi", "Sedam", "Shahabad", "Chittapur", "Aland", "Jewargi"],
        "taluks": ["Kalaburagi", "Sedam", "Chittapur", "Aland", "Afzalpur", "Chincholi", "Jewargi"],
        "villages": ["Kamalapur", "Malkhed", "Farhatabad", "Yadrami"],
    },
    "Hubballi-Dharwad / Dharwad": {
        "coords": (15.4589, 75.0078),
        "cities": ["Dharwad", "Hubballi", "Kalghatgi", "Kundgol", "Navalgund"],
        "taluks": ["Dharwad", "Hubballi", "Kalghatgi", "Kundgol", "Navalgund", "Alnavar", "Annigeri"],
        "villages": ["Garag", "Tadas", "Hebballi", "Amminbhavi"],
    },
    "Dharwad": {
        "coords": (15.4589, 75.0078),
        "cities": ["Dharwad", "Hubballi", "Kalghatgi", "Kundgol", "Navalgund"],
        "taluks": ["Dharwad", "Hubballi", "Kalghatgi", "Kundgol", "Navalgund"],
        "villages": ["Garag", "Hebballi", "Amminbhavi", "Morab"],
    },
    "Shivamogga": {
        "coords": (13.9299, 75.5681),
        "cities": ["Shivamogga", "Bhadravati", "Sagara", "Shikaripura", "Thirthahalli"],
        "taluks": ["Shivamogga", "Bhadravati", "Sagara", "Shikaripura", "Soraba", "Thirthahalli", "Hosanagara"],
        "villages": ["Ripponpet", "Anandapura", "Agumbe", "Kumsi"],
    },
    "Tumakuru": {
        "coords": (13.3379, 77.1173),
        "cities": ["Tumakuru", "Tiptur", "Sira", "Kunigal", "Gubbi", "Madhugiri"],
        "taluks": ["Tumakuru", "Tiptur", "Sira", "Kunigal", "Gubbi", "Madhugiri", "Pavagada", "Koratagere"],
        "villages": ["Kyathasandra", "Hebbur", "Nonavinakere", "Huliyur"],
    },
    "Udupi": {
        "coords": (13.3409, 74.7421),
        "cities": ["Udupi", "Kundapura", "Karkala", "Brahmavar"],
        "taluks": ["Udupi", "Kundapura", "Karkala", "Brahmavar", "Byndoor", "Kaup", "Hebri"],
        "villages": ["Malpe", "Kota", "Barkur", "Padubidri"],
    },
    "Hassan": {
        "coords": (13.0072, 76.0962),
        "cities": ["Hassan", "Arsikere", "Channarayapatna", "Holenarasipura", "Sakleshpur"],
        "taluks": ["Hassan", "Arsikere", "Belur", "Channarayapatna", "Holenarasipura", "Sakleshpur", "Alur", "Arkalgud"],
        "villages": ["Shravanabelagola", "Halebeedu", "Dudda", "Gorur"],
    },
    "Mumbai City": {"coords": (19.0760, 72.8777), "cities": ["Mumbai"], "taluks": ["Mumbai City"], "villages": ["Colaba", "Dadar", "Byculla"]},
    "Pune": {"coords": (18.5204, 73.8567), "cities": ["Pune", "Pimpri-Chinchwad", "Baramati"], "taluks": ["Pune City", "Haveli", "Baramati", "Mulshi"], "villages": ["Wagholi", "Paud", "Saswad"]},
    "Chennai": {"coords": (13.0827, 80.2707), "cities": ["Chennai"], "taluks": ["Egmore", "Mylapore", "Guindy", "Ambattur"], "villages": ["Sholinganallur", "Thiruvanmiyur"]},
    "New Delhi": {"coords": (28.6139, 77.2090), "cities": ["New Delhi"], "taluks": ["Chanakyapuri", "Delhi Cantt"], "villages": ["Mehrauli", "Najafgarh"]},
    "Jaipur": {"coords": (26.9124, 75.7873), "cities": ["Jaipur", "Sanganer", "Chomu"], "taluks": ["Jaipur", "Sanganer", "Amer", "Bassi"], "villages": ["Bagrana", "Achrol"]},
    "Patna": {"coords": (25.5941, 85.1376), "cities": ["Patna", "Danapur", "Barh"], "taluks": ["Patna Sadar", "Danapur", "Phulwari Sharif"], "villages": ["Bihta", "Maner"]},
    "Lucknow": {"coords": (26.8467, 80.9462), "cities": ["Lucknow", "Malihabad"], "taluks": ["Lucknow", "Mohanlalganj", "Bakshi Ka Talab"], "villages": ["Kakori", "Itaunja"]},
    "Hyderabad": {"coords": (17.3850, 78.4867), "cities": ["Hyderabad", "Secunderabad"], "taluks": ["Charminar", "Golconda", "Khairatabad"], "villages": ["Shamshabad", "Uppal"]},
    "Kolkata": {"coords": (22.5726, 88.3639), "cities": ["Kolkata"], "taluks": ["Alipore", "Behala"], "villages": ["Salt Lake", "Jadavpur"]},
    "Ernakulam": {"coords": (9.9816, 76.2999), "cities": ["Kochi", "Aluva", "Perumbavoor"], "taluks": ["Kanayannur", "Aluva", "Paravur"], "villages": ["Kalady", "Angamaly"]},
}

KNOWN_LOCATION_COORDS: dict[str, tuple[float, float]] = {
    "hullahalli": (12.1008, 76.5572),
    "debur": (12.1230, 76.6450),
    "nanjangud": (12.1190, 76.6800),
    "sosale": (12.2260, 76.8900),
    "bannur": (12.3330, 76.8600),
    "t. narasipura": (12.2110, 76.9030),
    "hunsur": (12.3070, 76.2860),
    "yelahanka": (13.1007, 77.5963),
}


def get_all_states() -> list[str]:
    """Return sorted list of all 36 Indian States and Union Territories."""
    return sorted(INDIA_STATES_AND_UTS.keys())


def get_districts_for_state(state: str) -> list[str]:
    """Return districts for a given state (tolerating slight spelling variations)."""
    if state in INDIA_STATES_AND_UTS:
        return INDIA_STATES_AND_UTS[state]
    match = difflib.get_close_matches(state or "", list(INDIA_STATES_AND_UTS.keys()), n=1, cutoff=0.6)
    if match:
        return INDIA_STATES_AND_UTS[match[0]]
    return []


def get_sublocations_for_district(district: str) -> dict[str, list[str]]:
    """Return cities, taluks, and villages for a district when available."""
    if district in DISTRICT_DETAILS:
        info = DISTRICT_DETAILS[district]
        return {
            "cities": list(info.get("cities", [])),
            "taluks": list(info.get("taluks", [])),
            "villages": list(info.get("villages", [])),
        }
    return {
        "cities": [district] if district else [],
        "taluks": [f"{district} Taluk"] if district else [],
        "villages": [],
    }


def search_india_locations(query: str, limit: int = 12) -> list[dict[str, str]]:
    """Fuzzy search across states, districts, cities, taluks, and villages."""
    q = (query or "").strip().lower()
    if not q:
        return []
    results: list[dict[str, str]] = []
    for state, districts in INDIA_STATES_AND_UTS.items():
        if q in state.lower():
            results.append({"label": f"{state} (State/UT)", "state": state, "district": "", "city": "", "village": ""})
        for dist in districts:
            if q in dist.lower():
                results.append({"label": f"{dist}, {state}", "state": state, "district": dist, "city": "", "village": ""})
            details = DISTRICT_DETAILS.get(dist, {})
            for city in details.get("cities", []):
                if q in city.lower():
                    results.append({"label": f"{city} (City/Town), {dist}, {state}", "state": state, "district": dist, "city": city, "village": ""})
            for vil in details.get("villages", []):
                if q in vil.lower():
                    results.append({"label": f"{vil} (Village), {dist}, {state}", "state": state, "district": dist, "city": "", "village": vil})
    if not results:
        all_names = list(INDIA_STATES_AND_UTS.keys()) + [d for ds in INDIA_STATES_AND_UTS.values() for d in ds]
        close = difflib.get_close_matches(query.strip(), all_names, n=5, cutoff=0.55)
        for name in close:
            if name in INDIA_STATES_AND_UTS:
                results.append({"label": f"{name} (Closest State Match)", "state": name, "district": "", "city": "", "village": ""})
            else:
                parent_state = next((s for s, ds in INDIA_STATES_AND_UTS.items() if name in ds), "")
                results.append({"label": f"{name}, {parent_state} (Closest Match)", "state": parent_state, "district": name, "city": "", "village": ""})
    return results[:limit]


def get_reference_coordinates(
    state: str = "",
    district: str = "",
    city_town: str = "",
    village_locality: str = "",
) -> tuple[float, float, str]:
    """Return best-available reference centroid (lat, lon, source_label) without faking GPS."""
    for candidate in (village_locality, city_town):
        key = (candidate or "").strip().lower()
        if key and key in KNOWN_LOCATION_COORDS:
            lat, lon = KNOWN_LOCATION_COORDS[key]
            return lat, lon, f"Reference Centroid ({candidate})"
    if district in DISTRICT_DETAILS:
        lat, lon = DISTRICT_DETAILS[district]["coords"]
        return lat, lon, f"District Reference Centroid ({district})"
    if state in STATE_CENTROIDS:
        lat, lon = STATE_CENTROIDS[state]
        return lat, lon, f"State Reference Centroid ({state})"
    return 20.5937, 78.9629, "India Center Reference"

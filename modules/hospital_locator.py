"""Phase 4: Government Hospital, PHC & CHC Locator module."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from services.geocoding_service import geocode_india_query
from services.hospital_locator_service import (
    FACILITY_CATEGORIES,
    fetch_nearby_government_facilities,
)
from services.i18n import dir_attr, t
from services.location_service import (
    get_all_states,
    get_districts_for_state,
    get_sublocations_for_district,
)
from services.map_service import build_leaflet_map_html


def render_hospital_locator_page(user: dict) -> None:
    """Render the interactive India-wide Government Hospital & PHC Locator."""
    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:22px 28px;" dir="{dir_attr()}">
            <div class="asha-hero-badge">🏥 {t('nav_hospitals')}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 6px 0;">{t('nav_hospitals')}</h2>
            <p style="color:#DCE8F5;margin:0;">
                Discover mapped Primary Health Centres, Community Health Centres, and Government Hospitals
                across India. Ownership is strictly verified from OpenStreetMap metadata—unverified facilities are never mislabeled.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    states = get_all_states()
    def_state = user.get("state") if user.get("state") in states else "Karnataka"

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        sel_state = st.selectbox(t("state_label"), states, index=states.index(def_state), key="hosp_state")
    with c2:
        dists = get_districts_for_state(sel_state)
        def_dist = user.get("district") if user.get("district") in dists else (dists[0] if dists else "")
        sel_dist = st.selectbox(
            t("district_label"),
            dists + ["Manual Entry"] if dists else ["Manual Entry"],
            index=dists.index(def_dist) if def_dist in dists else 0,
            key="hosp_dist",
        )
        if sel_dist == "Manual Entry":
            sel_dist = st.text_input("Enter District", key="hosp_dist_man")
    sub = get_sublocations_for_district(sel_dist)
    with c3:
        sel_city = st.text_input(f"{t('city_label')} / {t('village_label')}", value=user.get("city_town") or user.get("village_locality") or (sub["cities"][0] if sub["cities"] else ""), key="hosp_city")
    with c4:
        radius_km = st.selectbox("Distance Filter", [5, 10, 25, 50, 100], index=2, format_func=lambda r: f"Within {r} km", key="hosp_radius")

    f1, f2, f3 = st.columns([1.8, 1.2, 1.2])
    with f1:
        fac_filter = st.multiselect(
            "Facility Type Filter",
            options=FACILITY_CATEGORIES,
            default=[],
            placeholder="All verified public facility categories",
            key="hosp_fac_filter",
        )
    with f2:
        include_unverified = st.checkbox(
            "Also show unverified OSM health facilities",
            value=False,
            help="When unchecked, only facilities with OSM government/public ownership tags or PHC/CHC indicators are shown.",
            key="hosp_unverified",
        )
    with f3:
        view_mode = st.radio("View Mode", ["Map + List", "List Only"], horizontal=True, key="hosp_view_mode")

    b_col1, b_col2 = st.columns([1.4, 2.6])
    with b_col1:
        find_clicked = st.button(f"🏥 {t('find_hospitals_btn')}", type="primary", use_container_width=True, key="btn_find_hosp")
    with b_col2:
        st.caption("Uses OpenStreetMap Nominatim + Overpass API. Missing phone/website fields are clearly marked unverified.")

    geo = geocode_india_query("", state=sel_state, district=sel_dist, city_town=sel_city)
    center_lat, center_lon = geo["lat"], geo["lon"]

    # Optional manual coordinate override (e.g., after clicking "Use My Current Location" on map)
    with st.expander("📍 Optional: Override Search Coordinates (from Map / GPS)"):
        oc1, oc2 = st.columns(2)
        center_lat = oc1.number_input("Search Latitude", value=float(center_lat), format="%.5f", key="hosp_lat_override")
        center_lon = oc2.number_input("Search Longitude", value=float(center_lon), format="%.5f", key="hosp_lon_override")

    if find_clicked or "hosp_last_result" not in st.session_state:
        result = fetch_nearby_government_facilities(
            center_lat=center_lat,
            center_lon=center_lon,
            radius_km=float(radius_km),
            fallback_state=sel_state,
            fallback_district=sel_dist,
            include_unverified=include_unverified,
        )
        st.session_state["hosp_last_result"] = result
        st.session_state["hosp_last_center"] = (center_lat, center_lon)

    result = st.session_state["hosp_last_result"]
    facilities = result["facilities"]
    if fac_filter:
        facilities = [f for f in facilities if f["facility_type"] in fac_filter]

    if result["source_mode"] == "live":
        st.success(result["message"])
    elif result["source_mode"] == "cached":
        st.warning(result["message"])
    else:
        st.warning(result["message"])

    if view_mode == "Map + List":
        markers = [
            {
                "lat": f["latitude"],
                "lon": f["longitude"],
                "color": "#63C7C0" if f["is_government_verified"] else "#F07870",
                "radius": 9,
                "popup": (
                    f"<b>{f['name']}</b><br/>{f['facility_type']}<br/>"
                    f"Dist: {f['distance_km']} km<br/>{f['ownership_note']}"
                ),
            }
            for f in facilities[:60]
        ]
        zoom = 13 if radius_km <= 10 else (11 if radius_km <= 25 else 9)
        html = build_leaflet_map_html(
            center_lat=center_lat,
            center_lon=center_lon,
            zoom=zoom,
            selected_label=f"{sel_city or sel_dist}, {sel_state}",
            markers=markers,
            enable_geolocation_btn=True,
            height_px=400,
        )
        components.html(html, height=480)

    st.subheader(f"📋 Healthcare Facilities ({len(facilities)} shown)")
    if not facilities:
        st.info(
            "No matching facilities found for the selected filters. Try increasing the radius (50–100 km), "
            "clearing the facility type filter, or enabling unverified OSM facilities to inspect all mapped centres."
        )
        return

    for f in facilities[:40]:
        badge_color = "#34A8A0" if f["is_government_verified"] else "#D9534B"
        badge_text = "Verified Public / Gov Indicator" if f["is_government_verified"] else "Unverified Ownership (OSM)"
        nav_url = f"https://www.openstreetmap.org/directions?from={center_lat},{center_lon}&to={f['latitude']},{f['longitude']}"
        gmaps_url = f"https://www.google.com/maps/dir/?api=1&destination={f['latitude']},{f['longitude']}"

        st.markdown(
            f"""
            <div class="asha-story-card" style="padding:18px 22px;margin-bottom:12px;border-left:6px solid {badge_color};">
                <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;align-items:center;">
                    <h4 style="margin:0;color:#14243A;">🏥 {f['name']}</h4>
                    <span style="background:{badge_color};color:#fff;padding:4px 10px;border-radius:999px;font-size:0.78rem;font-weight:700;">
                        {f['facility_type']} · {badge_text}
                    </span>
                </div>
                <p style="margin:8px 0 6px 0;color:#4E5D73;font-size:0.92rem;line-height:1.55;">
                    <b>Address:</b> {f['address']}<br/>
                    <b>State / District / Locality:</b> {f['state'] or '-'} / {f['district'] or '-'} / {f['city_locality']}<br/>
                    <b>Coordinates:</b> <code>{f['latitude']:.5f}, {f['longitude']:.5f}</code> &nbsp;|&nbsp;
                    <b>Approx. Distance:</b> <b>{f['distance_km']} km</b><br/>
                    <b>Phone:</b> {f['phone']} &nbsp;|&nbsp;
                    <b>Website:</b> {f['website'] if f['website'] else 'Not available in OpenStreetMap'}<br/>
                    <b>Data Source:</b> {f['data_source']} ({f['ownership_note']})
                </p>
                <div style="display:flex;gap:14px;flex-wrap:wrap;font-size:0.88rem;font-weight:700;">
                    <a href="{nav_url}" target="_blank">🧭 OpenStreetMap Directions</a>
                    <a href="{gmaps_url}" target="_blank">📍 Google Maps Directions</a>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

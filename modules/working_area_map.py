"""Phase 3: India-wide Location Selection, Interactive Map, and My Assigned Village Map."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

from authentication.auth import get_user_by_id
from database.db import get_connection
from services.dashboard_service import update_user_working_location
from services.geocoding_service import geocode_india_query
from services.i18n import dir_attr, t
from services.location_service import (
    get_all_states,
    get_districts_for_state,
    get_reference_coordinates,
    get_sublocations_for_district,
    search_india_locations,
)
from services.map_service import build_leaflet_map_html


def render_location_and_map_page(user: dict) -> None:
    """Render India-wide location explorer, interactive Leaflet map, and Assigned Village Map."""
    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:22px 28px;" dir="{dir_attr()}">
            <div class="asha-hero-badge">🗺️ {t('nav_map')}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 6px 0;">{t('nav_map')}</h2>
            <p style="color:#DCE8F5;margin:0;">
                Explore all 36 Indian States &amp; UTs, search districts/cities/villages, view coordinates on OpenStreetMap,
                and manage ASHA working areas.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    tab_explore, tab_village = st.tabs(["🇮🇳 India Location Explorer & Map", "📍 My Assigned Village Map"])

    with tab_explore:
        _render_india_explorer(user)

    with tab_village:
        _render_assigned_village_map(user)


def _render_india_explorer(user: dict) -> None:
    search_q = st.text_input(
        "Search State, District, City or Village...",
        placeholder="e.g. Mysuru, Hullahalli, Nanjangud, Pune, Jaipur...",
        key="loc_search_bar",
    )
    if search_q.strip():
        matches = search_india_locations(search_q)
        if matches:
            chosen = st.selectbox(
                "Quick Match Results",
                options=matches,
                format_func=lambda m: m["label"],
                key="loc_quick_match",
            )
            if st.button("Apply Selected Search Result", key="btn_apply_search"):
                if chosen.get("state"):
                    st.session_state["map_state"] = chosen["state"]
                if chosen.get("district"):
                    st.session_state["map_district"] = chosen["district"]
                if chosen.get("city"):
                    st.session_state["map_city"] = chosen["city"]
                if chosen.get("village"):
                    st.session_state["map_village"] = chosen["village"]
                st.rerun()

    states = get_all_states()
    default_state = st.session_state.get("map_state") or user.get("state") or "Karnataka"
    if default_state not in states:
        default_state = "Karnataka"

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.text_input("Country", value="India", disabled=True, key="map_country")
        sel_state = st.selectbox(t("state_label"), states, index=states.index(default_state), key="map_sel_state")
    with c2:
        districts = get_districts_for_state(sel_state)
        dist_opts = districts + ["Other (Manual Entry)"]
        default_dist = st.session_state.get("map_district") or user.get("district") or (districts[0] if districts else "")
        d_idx = dist_opts.index(default_dist) if default_dist in dist_opts else len(dist_opts) - 1
        sel_dist_choice = st.selectbox(t("district_label"), dist_opts, index=d_idx, key="map_sel_dist")
        sel_dist = (
            st.text_input("Enter District", value=default_dist if default_dist not in districts else "", key="map_man_dist")
            if sel_dist_choice == "Other (Manual Entry)"
            else sel_dist_choice
        )
    sublocs = get_sublocations_for_district(sel_dist)
    with c3:
        city_opts = sublocs["cities"] + ["Other (Manual Entry)"]
        sel_city_choice = st.selectbox(t("city_label"), city_opts, key="map_sel_city")
        sel_city = (
            st.text_input("Enter City / Town", value=st.session_state.get("map_city", user.get("city_town") or ""), key="map_man_city")
            if sel_city_choice == "Other (Manual Entry)"
            else sel_city_choice
        )
        taluk_opts = sublocs["taluks"] + ["Other (Manual Entry)"]
        sel_taluk_choice = st.selectbox(t("taluk_label"), taluk_opts, key="map_sel_taluk")
        sel_taluk = (
            st.text_input("Enter Taluk / Block", value=user.get("taluk_block") or "", key="map_man_taluk")
            if sel_taluk_choice == "Other (Manual Entry)"
            else sel_taluk_choice
        )
    with c4:
        vil_opts = sublocs["villages"] + ["Other (Manual Entry)"]
        sel_vil_choice = st.selectbox(t("village_label"), vil_opts, key="map_sel_vil")
        sel_vil = (
            st.text_input("Enter Village / Locality", value=st.session_state.get("map_village", user.get("village_locality") or ""), key="map_man_vil")
            if sel_vil_choice == "Other (Manual Entry)"
            else sel_vil_choice
        )
        sel_pin = st.text_input(t("pin_label"), value=user.get("pin_code") or "", key="map_pin")

    # Geocode selected area
    geo = geocode_india_query(
        query=search_q.strip(),
        state=sel_state,
        district=sel_dist,
        city_town=sel_city,
        village_locality=sel_vil,
    )
    zoom_level = 13 if sel_vil else (11 if sel_city or sel_dist else 7)
    label = ", ".join(p for p in [sel_vil, sel_city, sel_dist, sel_state] if p) or "India"

    st.info(
        f"**Selected Location:** {label} · **Coordinates:** `{geo['lat']:.5f}, {geo['lon']:.5f}` · "
        f"**Source:** {geo['source']}"
    )

    map_html = build_leaflet_map_html(
        center_lat=geo["lat"],
        center_lon=geo["lon"],
        zoom=zoom_level,
        selected_label=label,
        enable_geolocation_btn=True,
        height_px=430,
    )
    components.html(map_html, height=510)

    with st.expander("💾 Save This Location to My Profile / Coordinate Entry"):
        mc1, mc2, mc3 = st.columns(3)
        lat_val = mc1.number_input("Latitude", value=float(geo["lat"]), format="%.5f", key="save_lat")
        lon_val = mc2.number_input("Longitude", value=float(geo["lon"]), format="%.5f", key="save_lon")
        phc_val = mc3.text_input("Assigned PHC", value=user.get("assigned_phc") or "", key="save_phc")
        if st.button("Save Working Location", type="primary", key="btn_save_map_loc"):
            ok, msg = update_user_working_location(
                user_id=user["id"],
                state=sel_state,
                district=sel_dist,
                city_town=sel_city,
                taluk_block=sel_taluk,
                village_locality=sel_vil,
                pin_code=sel_pin,
                assigned_phc=phc_val,
                latitude=lat_val,
                longitude=lon_val,
            )
            if ok:
                st.session_state["user"] = get_user_by_id(user["id"])
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)


def _render_assigned_village_map(user: dict) -> None:
    st.subheader("📍 My Assigned Village Map")

    lat = user.get("latitude")
    lon = user.get("longitude")
    source_note = "Saved Profile Coordinates"
    if lat is None or lon is None:
        lat, lon, source_note = get_reference_coordinates(
            state=user.get("state") or "Karnataka",
            district=user.get("district") or "Mysuru",
            city_town=user.get("city_town") or "",
            village_locality=user.get("village_locality") or "",
        )

    c_info, c_map = st.columns([1.0, 1.45], gap="large")
    with c_info:
        st.markdown(
            f"""
            <div class="asha-story-card" style="padding:20px;">
                <h4 style="margin-top:0;">Worker &amp; Area Details</h4>
                <p style="line-height:1.7;margin-bottom:0;">
                    <b>Name:</b> {user.get('full_name')}<br/>
                    <b>Worker / Staff ID:</b> {user.get('asha_worker_id') or 'N/A'}<br/>
                    <b>Assigned State:</b> {user.get('state') or 'Not set'}<br/>
                    <b>District:</b> {user.get('district') or 'Not set'}<br/>
                    <b>Taluk / Block:</b> {user.get('taluk_block') or 'Not set'}<br/>
                    <b>Village / Locality:</b> {user.get('village_locality') or 'Not set'}<br/>
                    <b>Assigned PHC:</b> {user.get('assigned_phc') or 'Not set'}<br/>
                    <b>Coordinates:</b> <code>{lat:.5f}, {lon:.5f}</code><br/>
                    <span style="font-size:0.8rem;color:#4E5D73;">Source: {source_note}</span>
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Privacy-controlled village summary (aggregated counts only, never exposing house GPS coordinates)
        with get_connection() as conn:
            village_counts = conn.execute(
                """
                SELECT COALESCE(NULLIF(city_village, ''), 'Unspecified Village') AS village,
                       COUNT(*) AS patient_count
                FROM patients
                GROUP BY village
                ORDER BY patient_count DESC
                """
            ).fetchall()
        st.write("")
        st.markdown("**🔒 Privacy-Controlled Patient Distribution (Village-Level Aggregates)**")
        for row in village_counts:
            st.markdown(f"- **{row['village']}**: `{row['patient_count']}` registered beneficiaries")

    with c_map:
        markers = [
            {
                "lat": float(lat),
                "lon": float(lon),
                "color": "#F2A541",
                "radius": 10,
                "popup": f"<b>Assigned PHC / Hub:</b> {user.get('assigned_phc') or 'Local Area'}",
            }
        ]
        village_map = build_leaflet_map_html(
            center_lat=float(lat),
            center_lon=float(lon),
            zoom=13,
            selected_label=f"{user.get('village_locality') or user.get('district') or 'Assigned Area'}",
            markers=markers,
            enable_geolocation_btn=True,
            height_px=420,
        )
        components.html(village_map, height=500)

    # Authorized Administrator area assignment tool
    if user.get("role") == "admin":
        st.divider()
        st.subheader("🛡️ Administrator: Assign ASHA Worker Geographical Area")
        with get_connection() as conn:
            ashas = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT u.id, u.full_name, u.asha_worker_id, u.assigned_phc,
                           COALESCE(l.state, '') AS state,
                           COALESCE(l.district, '') AS district,
                           COALESCE(l.village_locality, '') AS village_locality
                    FROM users u
                    LEFT JOIN locations l ON u.location_id = l.id
                    WHERE u.role = 'asha_worker'
                    """
                ).fetchall()
            ]
        if ashas:
            target_asha = st.selectbox(
                "Select ASHA Worker",
                ashas,
                format_func=lambda a: f"{a['full_name']} ({a.get('asha_worker_id') or a['id']})",
                key="adm_assign_asha",
            )
            ac1, ac2, ac3 = st.columns(3)
            new_state = ac1.selectbox("State", get_all_states(), index=get_all_states().index(target_asha["state"]) if target_asha.get("state") in get_all_states() else 0, key="adm_a_state")
            dists = get_districts_for_state(new_state)
            new_dist = ac2.selectbox("District", dists or [target_asha.get("district") or "Mysuru"], key="adm_a_dist")
            new_vil = ac3.text_input("Village / Locality", value=target_asha.get("village_locality") or "", key="adm_a_vil")
            ac4, ac5 = st.columns(2)
            new_taluk = ac4.text_input("Taluk / Block", value="", key="adm_a_taluk")
            new_phc = ac5.text_input("Assigned PHC", value=target_asha.get("assigned_phc") or "", key="adm_a_phc")
            if st.button("Assign Working Area", type="primary", key="btn_adm_assign_area"):
                g = geocode_india_query("", state=new_state, district=new_dist, village_locality=new_vil)
                ok, msg = update_user_working_location(
                    user_id=target_asha["id"],
                    state=new_state,
                    district=new_dist,
                    city_town="",
                    taluk_block=new_taluk,
                    village_locality=new_vil,
                    pin_code="",
                    assigned_phc=new_phc,
                    latitude=g["lat"],
                    longitude=g["lon"],
                )
                if ok:
                    st.success(f"Updated working area for {target_asha['full_name']}: {msg}")
                else:
                    st.error(msg)

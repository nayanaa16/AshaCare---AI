"""Database-backed, 5-language Workspace Overview and Smart Dashboard for AshaCare AI."""

from __future__ import annotations

import streamlit as st

from authentication.auth import get_user_by_id
from services.dashboard_service import (
    get_dashboard_metrics,
    mark_notification_read,
    update_user_working_location,
)
from services.i18n import dir_attr, nav_label, role_label, t
from services.india_states import INDIA_STATES_AND_UTS


def _switch_module(target_nav_key: str) -> None:
    st.session_state["workspace_nav_target"] = target_nav_key
    st.rerun()


def render_workspace_overview(user: dict) -> None:
    """Render the live database-backed, multilingual Workspace Overview & role dashboard."""
    role_key = user.get("role", "asha_worker")
    r_label = role_label(role_key)
    metrics = get_dashboard_metrics(user)
    d = dir_attr()

    loc_parts = [
        p
        for p in [
            user.get("village_locality"),
            user.get("taluk_block"),
            user.get("city_town"),
            user.get("district"),
            user.get("state"),
        ]
        if p
    ]
    loc_text = ", ".join(loc_parts) if loc_parts else "India (Location not set)"

    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:26px 30px;" dir="{d}">
            <div class="asha-hero-badge">🩺 {r_label} · {t('nav_overview')}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 8px 0;">{t('dash_greeting')}, {user.get('full_name', 'User')}!</h2>
            <p style="color:#DCE8F5;margin:0;line-height:1.6;">
                <b>ID:</b> {user.get('asha_worker_id') or 'N/A'} &nbsp;|&nbsp;
                <b>{t('village_label')}:</b> {user.get('village_locality') or '-'} &nbsp;|&nbsp;
                <b>{t('district_label')} / {t('state_label')}:</b> {user.get('district') or '-'}, {user.get('state') or '-'}<br/>
                <b>{t('phc_label')}:</b> {user.get('assigned_phc') or '-'} &nbsp;|&nbsp;
                <b>Location:</b> {loc_text}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    k1, k2, k3, k4, k5 = st.columns(5, gap="medium")
    kpis = [
        (k1, f"👥 {t('kpi_beneficiaries')}", metrics["total_patients"], "accent-saffron"),
        (k2, f"🤰 {t('kpi_pregnant')}", metrics["pregnant_women"], "accent-coral"),
        (k3, f"👶 {t('kpi_newborns')}", metrics["newborns_count"], "accent-teal"),
        (k4, f"📅 {t('kpi_pending_fu')}", metrics["pending_followups"], "accent-navy"),
        (k5, f"✅ {t('kpi_completed_visits')}", metrics["completed_visits"], "accent-teal"),
    ]
    for col, label, val, cls in kpis:
        with col:
            st.markdown(
                f"""
                <div class="asha-feature-card {cls}" style="padding:18px 16px;" dir="{d}">
                    <div style="font-size:0.86rem;font-weight:700;color:#4E5D73;">{label}</div>
                    <div style="font-size:2rem;font-weight:800;color:#14243A;margin-top:4px;">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.write("")

    if role_key == "admin" and metrics["extra_admin"]:
        adm = metrics["extra_admin"]
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Total Registered Users", adm["total_users"])
        a2.metric("Active ASHA Workers", adm["asha_count"])
        a3.metric("Pending Verifications", adm["pending_verifications"])
        a4.metric("Audit Log Events", adm["audit_count"])
    elif role_key == "doctor":
        d1, d2, d3 = st.columns(3)
        d1.metric("Pregnancies Needing Review", metrics["review_required"])
        d2.metric("Open Referrals", metrics["open_referrals"])
        d3.metric("Overdue Community Follow-ups", metrics["overdue_visits"])

    left_col, right_col = st.columns([1.25, 1.0], gap="large")

    with left_col:
        st.subheader(f"🔔 {t('notifications_title')}")
        notifs = metrics["notifications"]
        if not notifs:
            st.info("No active notifications.")
        else:
            for item in notifs:
                badge = "🔴" if item["category"] == "alert" else ("🟠" if item["category"] == "warning" else "🔵")
                status_tag = "Unread" if not item["is_read"] else "Read"
                nc1, nc2 = st.columns([4.5, 1.2])
                with nc1:
                    st.markdown(
                        f"**{badge} {item['title']}** *({status_tag})*  \n"
                        f"<span style='color:#4E5D73;font-size:0.9rem;'>{item['message']}</span>",
                        unsafe_allow_html=True,
                    )
                with nc2:
                    if not item["is_read"]:
                        if st.button(t("mark_read"), key=f"notif_read_{item['id']}"):
                            mark_notification_read(item["id"])
                            st.rerun()

        st.divider()
        st.subheader(f"📅 {t('followups_title')}")
        if not metrics["upcoming_followups"]:
            st.info("No scheduled follow-ups found.")
        else:
            for fu in metrics["upcoming_followups"]:
                icon = "⚠️" if fu["status"] == "Overdue" else ("✅" if fu["status"] == "Completed" else "📌")
                st.markdown(
                    f"- {icon} **{fu['patient_name']}** ({fu['city_village'] or 'Village'}) — "
                    f"*{fu['category']}* · Due: `{fu['due_date']}` · Status: **{fu['status']}**  \n"
                    f"  <span style='color:#4E5D73;font-size:0.85rem;'>{fu['notes']}</span>",
                    unsafe_allow_html=True,
                )

    with right_col:
        st.subheader(f"⚡ {t('quick_actions')}")
        qa1, qa2 = st.columns(2)
        with qa1:
            if st.button(nav_label("nav_map"), use_container_width=True, key="qa_map"):
                _switch_module("nav_map")
            if st.button(nav_label("nav_patients"), use_container_width=True, key="qa_patients"):
                _switch_module("nav_patients")
            if st.button(nav_label("nav_insights"), use_container_width=True, key="qa_reports"):
                _switch_module("nav_insights")
        with qa2:
            if st.button(nav_label("nav_hospitals"), use_container_width=True, key="qa_hosp"):
                _switch_module("nav_hospitals")
            if st.button(nav_label("nav_ai_voice"), type="primary", use_container_width=True, key="qa_voice"):
                _switch_module("nav_ai_voice")
            if role_key in ("doctor", "admin"):
                if st.button(nav_label("nav_portal"), use_container_width=True, key="qa_portal"):
                    _switch_module("nav_portal")

        st.divider()
        st.subheader(f"🏠 {t('recent_visits')}")
        if not metrics["recent_visits"]:
            st.info("No home visits recorded yet.")
        else:
            for v in metrics["recent_visits"]:
                st.markdown(
                    f"- **{v['visit_date']}** · {v['patient_name']} (*{v['visit_type']}*)  \n"
                    f"  <span style='color:#4E5D73;font-size:0.85rem;'>{v['observations']}</span>",
                    unsafe_allow_html=True,
                )

        with st.expander(f"✏️ {t('edit_location_profile')}"):
            states = sorted(INDIA_STATES_AND_UTS.keys())
            cur_state = user.get("state") if user.get("state") in states else "Karnataka"
            e_state = st.selectbox(t("state_label"), states, index=states.index(cur_state), key="prof_state")
            dists = INDIA_STATES_AND_UTS.get(e_state, [])
            cur_dist = user.get("district") or ""
            dist_opts = dists + ["Other (Enter Manually)"]
            dist_idx = dist_opts.index(cur_dist) if cur_dist in dists else len(dist_opts) - 1
            e_dist_sel = st.selectbox(t("district_label"), dist_opts, index=dist_idx, key="prof_dist_sel")
            e_dist = st.text_input("District Name", value=cur_dist, key="prof_dist_man") if e_dist_sel == "Other (Enter Manually)" else e_dist_sel
            e_city = st.text_input(t("city_label"), value=user.get("city_town") or "", key="prof_city")
            e_taluk = st.text_input(t("taluk_label"), value=user.get("taluk_block") or "", key="prof_taluk")
            e_vil = st.text_input(t("village_label"), value=user.get("village_locality") or "", key="prof_vil")
            e_pin = st.text_input(t("pin_label"), value=user.get("pin_code") or "", key="prof_pin")
            e_phc = st.text_input(t("phc_label"), value=user.get("assigned_phc") or "", key="prof_phc")
            if st.button("💾 Save Location Profile", type="primary", key="prof_save"):
                ok, msg = update_user_working_location(
                    user_id=user["id"],
                    state=e_state,
                    district=e_dist,
                    city_town=e_city,
                    taluk_block=e_taluk,
                    village_locality=e_vil,
                    pin_code=e_pin,
                    assigned_phc=e_phc,
                    latitude=user.get("latitude"),
                    longitude=user.get("longitude"),
                )
                if ok:
                    st.session_state["user"] = get_user_by_id(user["id"])
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

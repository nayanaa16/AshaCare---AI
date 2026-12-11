"""Phase 7: Authorized Doctor / Medical Officer & Administrator Portals."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from authentication.auth import ROLES, has_role
from database.db import get_connection, log_audit, utc_now
from services.i18n import dir_attr, role_label, t


def render_admin_doctor_portal(user: dict) -> None:
    """Render role-restricted Doctor / Medical Officer and Administrator tools."""
    if not has_role(user, ("doctor", "admin")):
        st.error("Access Denied: Only Doctors / Medical Officers and Administrators can open this portal.")
        return

    role = user.get("role")
    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:22px 28px;" dir="{dir_attr()}">
            <div class="asha-hero-badge">🛡️ {t('nav_portal')} · {role_label(role)}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 6px 0;">{t('portal_title')}</h2>
            <p style="color:#DCE8F5;margin:0;">
                Review patient referrals, document medical officer consultations, verify ASHA registrations,
                and inspect system audit logs.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    if role == "admin":
        t_doc, t_adm_users, t_adm_fac, t_adm_logs = st.tabs([
            "🩺 Clinical & Referral Review",
            "👥 User & Role Verification",
            "🏥 PHC / Facility Registry",
            "📜 Audit Logs",
        ])
        with t_doc:
            _render_doctor_review_panel(user)
        with t_adm_users:
            _render_admin_users_panel(user)
        with t_adm_fac:
            _render_admin_facilities_panel(user)
        with t_adm_logs:
            _render_admin_audit_logs()
    else:
        _render_doctor_review_panel(user)


def _render_doctor_review_panel(user: dict) -> None:
    st.subheader("🩺 Medical Officer Referral & Maternal/Child Review")
    with get_connection() as conn:
        referrals = [
            dict(r)
            for r in conn.execute(
                """
                SELECT r.*, p.full_name AS patient_name, p.patient_uid, p.city_village
                FROM referrals r
                JOIN patients p ON r.patient_id = p.id
                ORDER BY CASE WHEN r.status='Open' THEN 0 ELSE 1 END, r.id DESC
                """
            ).fetchall()
        ]
        pregnancies = [
            dict(r)
            for r in conn.execute(
                """
                SELECT pr.*, p.full_name AS mother_name, p.patient_uid
                FROM pregnancy_records pr
                JOIN patients p ON pr.patient_id = p.id
                ORDER BY CASE WHEN pr.review_status='Needs Medical Review' THEN 0 ELSE 1 END, pr.id DESC
                """
            ).fetchall()
        ]

    if referrals:
        st.markdown("**Open & Recent Referrals**")
        st.dataframe(pd.DataFrame(referrals)[["id", "patient_uid", "patient_name", "target_facility", "urgency", "status", "reason"]], use_container_width=True, hide_index=True)

        sel_ref = st.selectbox("Select Referral to Consult & Update", referrals, format_func=lambda r: f"#{r['id']} · {r['patient_name']} ({r['status']})", key="doc_ref_sel")
        if sel_ref:
            obs = st.text_area("Doctor Consultation Observations *", key="doc_obs")
            rec = st.text_area("Medical Recommendations / Follow-up Plan", key="doc_rec")
            new_st = st.selectbox("Update Referral Status", ["Under Review", "Completed", "Closed"], key="doc_ref_st")
            if st.button("💾 Save Medical Consultation & Update Status", type="primary", key="btn_doc_save"):
                if not obs.strip():
                    st.error("Consultation observations are required.")
                else:
                    now = utc_now()
                    with get_connection() as conn:
                        conn.execute(
                            """
                            INSERT INTO consultations (patient_id, pregnancy_id, doctor_id, consultation_date, observations, recommendations, review_status, created_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (sel_ref["patient_id"], sel_ref.get("pregnancy_id"), user["id"], date.today().isoformat(), obs.strip(), rec.strip(), new_st, now),
                        )
                        conn.execute(
                            "UPDATE referrals SET status = ?, reviewed_by = ?, updated_at = ? WHERE id = ?",
                            (new_st, user["id"], now, sel_ref["id"]),
                        )
                        if sel_ref.get("pregnancy_id") and new_st in ("Completed", "Closed"):
                            conn.execute(
                                "UPDATE pregnancy_records SET review_status = 'Reviewed by MO', updated_at = ? WHERE id = ?",
                                (now, sel_ref["pregnancy_id"]),
                            )
                    log_audit("MEDICAL_CONSULTATION_LOGGED", user_id=user["id"], entity_type="referrals", entity_id=str(sel_ref["id"]))
                    st.success("Consultation recorded and referral updated.")
                    st.rerun()
    else:
        st.info("No referrals currently queued.")

    if pregnancies:
        st.divider()
        st.markdown("**Maternal Health Review Queue**")
        st.dataframe(pd.DataFrame(pregnancies)[["mother_uid", "mother_name", "edd_date", "review_status", "warning_indicators"]], use_container_width=True, hide_index=True)


def _render_admin_users_panel(admin_user: dict) -> None:
    st.subheader("👥 Manage Users, Verification & Role Permissions")
    with get_connection() as conn:
        users = [
            dict(r)
            for r in conn.execute(
                "SELECT id, full_name, mobile, email, role, asha_worker_id, assigned_phc, is_verified, is_active, is_demo FROM users ORDER BY id ASC"
            ).fetchall()
        ]
    st.dataframe(pd.DataFrame(users), use_container_width=True, hide_index=True)

    sel_u = st.selectbox("Select User Account to Manage", users, format_func=lambda u: f"#{u['id']} · {u['full_name']} ({u['role']})", key="adm_u_sel")
    if sel_u:
        c1, c2, c3 = st.columns(3)
        new_role = c1.selectbox("Role", list(ROLES.keys()), index=list(ROLES.keys()).index(sel_u["role"]), key="adm_u_role")
        verified = c2.checkbox("Verified Registration", value=bool(sel_u["is_verified"]), key="adm_u_ver")
        active = c3.checkbox("Account Active", value=bool(sel_u["is_active"]), key="adm_u_act")
        if st.button("Update User Permissions", type="primary", key="btn_adm_u_save"):
            with get_connection() as conn:
                conn.execute(
                    "UPDATE users SET role = ?, is_verified = ?, is_active = ?, updated_at = ? WHERE id = ?",
                    (new_role, int(verified), int(active), utc_now(), sel_u["id"]),
                )
            log_audit("ADMIN_UPDATED_USER", user_id=admin_user["id"], entity_type="users", entity_id=str(sel_u["id"]), details={"role": new_role, "verified": verified, "active": active})
            st.success("User permissions updated.")
            st.rerun()


def _render_admin_facilities_panel(admin_user: dict) -> None:
    st.subheader("🏥 PHC & Healthcare Facility Registry")
    with st.expander("➕ Add Verified Public PHC / Facility Record"):
        f_name = st.text_input("Facility Name *", key="adm_f_name")
        fc1, fc2, fc3 = st.columns(3)
        f_type = fc1.selectbox("Facility Type", ["Primary Health Centre (PHC)", "Community Health Centre (CHC)", "District Hospital", "Government Hospital"], key="adm_f_type")
        f_state = fc2.text_input("State", value="Karnataka", key="adm_f_state")
        f_dist = fc3.text_input("District", value="Mysuru", key="adm_f_dist")
        f_addr = st.text_input("Address", key="adm_f_addr")
        fc4, fc5 = st.columns(2)
        f_lat = fc4.number_input("Latitude", value=12.1008, format="%.5f", key="adm_f_lat")
        f_lon = fc5.number_input("Longitude", value=76.5572, format="%.5f", key="adm_f_lon")
        if st.button("Save Facility Record", type="primary", key="btn_adm_f_save"):
            if f_name.strip():
                with get_connection() as conn:
                    conn.execute(
                        """
                        INSERT INTO healthcare_facilities (
                            osm_id, name, facility_type, ownership, address, state, district,
                            latitude, longitude, data_source, verified, cached_at
                        )
                        VALUES (?, ?, ?, 'Administrator Verified Public Record', ?, ?, ?, ?, ?, 'Admin Registry', 1, ?)
                        """,
                        (f"admin-{date.today().isoformat()}-{f_name[:8]}", f_name.strip(), f_type, f_addr.strip(), f_state.strip(), f_dist.strip(), f_lat, f_lon, utc_now()),
                    )
                log_audit("FACILITY_ADDED", user_id=admin_user["id"], entity_type="healthcare_facilities", entity_id=f_name.strip())
                st.success("Facility added.")
                st.rerun()

    with get_connection() as conn:
        facs = [dict(r) for r in conn.execute("SELECT id, name, facility_type, state, district, data_source, verified FROM healthcare_facilities ORDER BY id DESC LIMIT 50").fetchall()]
    if facs:
        st.dataframe(pd.DataFrame(facs), use_container_width=True, hide_index=True)
    else:
        st.info("No cached or registered facilities yet.")


def _render_admin_audit_logs() -> None:
    st.subheader("📜 Recent System Audit Logs")
    with get_connection() as conn:
        logs = [dict(r) for r in conn.execute("SELECT id, user_id, action, entity_type, entity_id, details, created_at FROM audit_logs ORDER BY id DESC LIMIT 100").fetchall()]
    if logs:
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
    else:
        st.info("No audit events logged yet.")

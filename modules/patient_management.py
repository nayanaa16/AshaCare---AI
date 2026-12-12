"""Phase 5: Patient Management, Maternal Health, Newborn/Child, Vaccination & Follow-ups UI."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from database.db import get_connection, utc_now
from services.i18n import dir_attr, t
from services.location_service import get_all_states, get_districts_for_state
from services.patient_service import (
    calculate_edd_and_weeks,
    confirm_vaccination,
    delete_patient,
    generate_patient_qr_bytes,
    get_sms_configuration_status,
    list_patients,
    record_anc_visit,
    register_newborn,
    register_patient,
    register_pregnancy,
    save_patient_document,
    send_followup_sms,
    sync_pending_records,
    update_patient,
)


def render_patient_maternal_child_page(user: dict) -> None:
    """Render the comprehensive Phase 5 beneficiary management workspace."""
    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:22px 28px;" dir="{dir_attr()}">
            <div class="asha-hero-badge">👩‍⚕️ {t('nav_patients')}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 6px 0;">{t('patients_title')}</h2>
            <p style="color:#DCE8F5;margin:0;">
                Manage patient profiles, QR health cards, antenatal/postnatal visits, newborn growth,
                Indian immunization schedules, follow-up reminders, and offline sync.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    tabs = st.tabs([
        f"📋 {t('tab_patients')}",
        f"🤰 {t('tab_maternal')}",
        f"👶 {t('tab_child')}",
        f"💉 {t('tab_vaccines')}",
        f"📅 {t('tab_followups')}",
    ])

    with tabs[0]:
        _render_patients_tab(user)
    with tabs[1]:
        _render_maternal_tab(user)
    with tabs[2]:
        _render_child_tab(user)
    with tabs[3]:
        _render_vaccination_tab(user)
    with tabs[4]:
        _render_followups_tab(user)


def _render_patients_tab(user: dict) -> None:
    # Offline-first status bar
    with get_connection() as conn:
        pending_sync = conn.execute("SELECT COUNT(*) AS c FROM sync_queue WHERE status = 'pending'").fetchone()["c"]
    sc1, sc2, sc3 = st.columns([2, 1.5, 1.5])
    offline_mode = sc1.toggle("Simulate Offline Mode (Queue records locally)", value=False, key="pat_offline_toggle")
    sc2.info(f"Pending Sync Queue: **{pending_sync}** record(s)")
    with sc3:
        if st.button("🔄 Synchronize Pending Records", use_container_width=True, key="btn_sync_queue"):
            s_cnt, f_cnt, notes = sync_pending_records(user["id"])
            if s_cnt or f_cnt:
                st.success(f"Synced {s_cnt} record(s), Failed: {f_cnt}")
                for n in notes:
                    st.caption(n)
            else:
                st.info("No pending records in queue.")

    with st.expander("➕ Register New Beneficiary / Patient", expanded=False):
        r1, r2, r3 = st.columns(3)
        p_name = r1.text_input("Full Name *", key="np_name")
        p_dob = r2.date_input("Date of Birth", value=date(1998, 1, 1), min_value=date(1920, 1, 1), max_value=date.today(), key="np_dob")
        calc_age = max(0, (date.today() - p_dob).days // 365)
        p_age = r3.number_input("Age (Years)", min_value=0, max_value=120, value=calc_age, key="np_age")

        r4, r5, r6 = st.columns(3)
        p_gender = r4.selectbox("Gender", ["Female", "Male", "Other"], key="np_gender")
        p_mobile = r5.text_input("Mobile Number", key="np_mobile")
        p_emerg = r6.text_input("Emergency Contact", key="np_emerg")

        r7, r8, r9 = st.columns(3)
        states = get_all_states()
        def_st = user.get("state") if user.get("state") in states else "Karnataka"
        p_state = r7.selectbox("State", states, index=states.index(def_st), key="np_state")
        dists = get_districts_for_state(p_state)
        def_d = user.get("district") if user.get("district") in dists else (dists[0] if dists else "")
        p_dist = r8.selectbox("District", dists or [def_d], index=dists.index(def_d) if def_d in dists else 0, key="np_dist")
        p_vil = r9.text_input("City / Village", value=user.get("village_locality") or "", key="np_vil")

        r10, r11, r12 = st.columns(3)
        p_taluk = r10.text_input("Taluk / Block", value=user.get("taluk_block") or "", key="np_taluk")
        p_pin = r11.text_input("PIN Code", value=user.get("pin_code") or "", key="np_pin")
        p_fam = r12.text_input("Family ID (Optional)", placeholder="e.g. FAM-MYS-010", key="np_fam")

        p_addr = st.text_input("Address", key="np_addr")
        m1, m2, m3 = st.columns(3)
        p_bg = m1.selectbox("Blood Group (Optional)", ["", "A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"], key="np_bg")
        p_allergy = m2.text_input("Allergies", value="None known", key="np_allergy")
        p_cond = m3.text_input("Existing Health Conditions", key="np_cond")
        p_hist = st.text_area("Medical History", key="np_hist")
        p_consent = st.checkbox("Beneficiary / Guardian verbal or written consent recorded *", value=True, key="np_consent")

        if st.button("✅ Save Patient Record", type="primary", key="btn_reg_patient"):
            ok, msg, _ = register_patient(
                {
                    "full_name": p_name,
                    "date_of_birth": p_dob.isoformat(),
                    "age": p_age,
                    "gender": p_gender,
                    "mobile": p_mobile,
                    "emergency_contact": p_emerg,
                    "state": p_state,
                    "district": p_dist,
                    "taluk_block": p_taluk,
                    "city_village": p_vil,
                    "pin_code": p_pin,
                    "family_code": p_fam,
                    "address": p_addr,
                    "blood_group": p_bg,
                    "allergies": p_allergy,
                    "existing_conditions": p_cond,
                    "medical_history": p_hist,
                    "consent_recorded": p_consent,
                },
                user_id=user["id"],
                offline_mode=offline_mode,
            )
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    # Search & filter
    fc1, fc2 = st.columns([2.2, 1])
    search_txt = fc1.text_input("🔍 Search by Name, Patient ID, Mobile, or Village", key="pat_search")
    gender_flt = fc2.selectbox("Filter Gender", ["All", "Female", "Male", "Other"], key="pat_gender_flt")

    patients = list_patients(user, search=search_txt, gender_filter=gender_flt)
    st.caption(f"Showing **{len(patients)}** patient record(s)")
    if not patients:
        st.info("No patients match your search.")
        return

    df = pd.DataFrame(patients)[["patient_uid", "full_name", "age", "gender", "mobile", "city_village", "district", "existing_conditions", "registration_date"]]
    st.dataframe(df, use_container_width=True, hide_index=True)

    sel_pat = st.selectbox(
        "Select Patient to View Profile / QR / Edit / Upload Documents",
        patients,
        format_func=lambda p: f"{p['patient_uid']} — {p['full_name']} ({p['city_village'] or 'Village'})",
        key="pat_profile_select",
    )
    if sel_pat:
        pc1, pc2 = st.columns([1.8, 1])
        with pc1:
            st.markdown(
                f"""
                <div class="asha-story-card" style="padding:18px;">
                    <h4 style="margin-top:0;">{sel_pat['full_name']} ({sel_pat['patient_uid']})</h4>
                    <p style="line-height:1.6;color:#4E5D73;margin-bottom:0;">
                        <b>Age / Gender:</b> {sel_pat['age']} yrs · {sel_pat['gender']} &nbsp;|&nbsp;
                        <b>Blood Group:</b> {sel_pat['blood_group'] or 'Not recorded'}<br/>
                        <b>Mobile:</b> {sel_pat['mobile'] or 'N/A'} &nbsp;|&nbsp;
                        <b>Emergency:</b> {sel_pat['emergency_contact'] or 'N/A'}<br/>
                        <b>Location:</b> {sel_pat['city_village']}, {sel_pat['taluk_block']}, {sel_pat['district']}, {sel_pat['state']} {sel_pat['pin_code']}<br/>
                        <b>Conditions:</b> {sel_pat['existing_conditions'] or 'None'} &nbsp;|&nbsp;
                        <b>Allergies:</b> {sel_pat['allergies'] or 'None'}<br/>
                        <b>History:</b> {sel_pat['medical_history'] or 'None'}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander("✏️ Edit or Delete Patient"):
                ed_name = st.text_input("Name", value=sel_pat["full_name"], key="ed_p_name")
                ed_mob = st.text_input("Mobile", value=sel_pat["mobile"] or "", key="ed_p_mob")
                ed_vil = st.text_input("Village", value=sel_pat["city_village"] or "", key="ed_p_vil")
                ed_cond = st.text_input("Conditions", value=sel_pat["existing_conditions"] or "", key="ed_p_cond")
                ed_hist = st.text_area("Medical History", value=sel_pat["medical_history"] or "", key="ed_p_hist")
                eb1, eb2 = st.columns(2)
                if eb1.button("Save Changes", type="primary", key="btn_ed_pat_save"):
                    ok, msg = update_patient(
                        sel_pat["id"],
                        {"full_name": ed_name, "mobile": ed_mob, "city_village": ed_vil, "existing_conditions": ed_cond, "medical_history": ed_hist},
                        user=user,
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
                if eb2.button("🗑️ Delete Record", key="btn_del_pat"):
                    ok, msg = delete_patient(sel_pat["id"], user=user)
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
        with pc2:
            qr_bytes = generate_patient_qr_bytes(sel_pat)
            st.image(qr_bytes, caption=f"QR Health ID: {sel_pat['patient_uid']}", width=180)
            up_file = st.file_uploader("Upload Medical Document", type=["pdf", "png", "jpg", "jpeg", "txt"], key="pat_doc_upload")
            doc_note = st.text_input("Document Note", key="pat_doc_note")
            if up_file and st.button("Securely Upload Document", key="btn_upload_doc"):
                ok, msg = save_patient_document(
                    sel_pat["id"], up_file.name, up_file.getvalue(), up_file.type or "", doc_note, user["id"]
                )
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)


def _render_maternal_tab(user: dict) -> None:
    st.subheader("🤰 Pregnancy Registration & Antenatal/Postnatal Care")
    st.info("Screening alerts highlight criteria requiring qualified Medical Officer review and are NOT autonomous diagnoses.")

    patients = [p for p in list_patients(user) if p["gender"] == "Female" and (p["age"] or 0) >= 14]
    with st.expander("➕ Register New Pregnancy"):
        if not patients:
            st.warning("Register an adult female beneficiary first.")
        else:
            sel_m = st.selectbox("Select Mother", patients, format_func=lambda p: f"{p['patient_uid']} — {p['full_name']}", key="preg_mother_sel")
            lmp = st.date_input("Last Menstrual Period (LMP)", value=date.today(), max_value=date.today(), key="preg_lmp")
            edd_iso, weeks = calculate_edd_and_weeks(lmp.isoformat())
            st.caption(f"Calculated EDD: **{edd_iso}** · Estimated Gestation: **{weeks} weeks**")
            hist = st.text_area("Relevant Obstetric / Medical History", key="preg_hist")
            phc = st.text_input("Assigned PHC", value=user.get("assigned_phc") or "", key="preg_phc")
            if st.button("Save Pregnancy Record", type="primary", key="btn_save_preg"):
                ok, msg = register_pregnancy(sel_m["id"], lmp.isoformat(), hist, phc, user["id"])
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with get_connection() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT pr.*, p.full_name AS mother_name, p.age AS mother_age, p.patient_uid
                FROM pregnancy_records pr
                JOIN patients p ON pr.patient_id = p.id
                ORDER BY pr.id DESC
                """
            ).fetchall()
        ]
    if not rows:
        st.info("No pregnancy records available.")
        return

    for pr in rows:
        _, wk = calculate_edd_and_weeks(pr["lmp_date"])
        pct = min(1.0, max(0.0, wk / 40.0))
        badge = "⚠️ Needs Medical Review" if pr["review_status"] == "Needs Medical Review" else "✅ Routine Monitoring"
        st.markdown(
            f"**{pr['mother_uid']} — {pr['mother_name']}** ({pr['mother_age']} yrs) · "
            f"LMP: `{pr['lmp_date']}` · EDD: `{pr['edd_date']}` · Week: **{wk}/40** · **{badge}**"
        )
        st.progress(pct, text=f"Gestational Progress: {wk} of 40 weeks")
        if pr["warning_indicators"]:
            st.warning(pr["warning_indicators"])

    sel_pr = st.selectbox("Select Pregnancy to Log Antenatal Visit", rows, format_func=lambda r: f"{r['mother_uid']} — {r['mother_name']}", key="anc_sel_preg")
    if sel_pr:
        ac1, ac2, ac3 = st.columns(3)
        bp = ac1.text_input("Blood Pressure (e.g. 120/80)", value="118/76", key="anc_bp")
        hb = ac2.number_input("Hemoglobin (g/dL)", min_value=3.0, max_value=20.0, value=11.0, step=0.1, key="anc_hb")
        wt = ac3.number_input("Weight (kg)", min_value=25.0, max_value=150.0, value=56.0, step=0.5, key="anc_wt")
        obs = st.text_input("Check-up Observations", key="anc_obs")
        warn = st.text_input("Warning Indicators (swelling, bleeding, severe headache, etc.)", key="anc_warn")
        if st.button("Record Antenatal Visit", type="primary", key="btn_record_anc"):
            ok, msg, flags = record_anc_visit(sel_pr["id"], date.today().isoformat(), bp, hb, wt, obs, warn, user["id"])
            if ok:
                st.success(msg)
                for fl in flags:
                    st.warning(fl)
                st.rerun()
            else:
                st.error(msg)


def _render_child_tab(user: dict) -> None:
    st.subheader("👶 Newborn & Child Health Monitoring")
    mothers = [p for p in list_patients(user) if p["gender"] == "Female" and (p["age"] or 0) >= 14]
    with st.expander("➕ Register Newborn Linked to Mother"):
        if not mothers:
            st.warning("Register a mother record first.")
        else:
            m_sel = st.selectbox("Mother", mothers, format_func=lambda m: f"{m['patient_uid']} — {m['full_name']}", key="nb_mother")
            nc1, nc2, nc3 = st.columns(3)
            c_name = nc1.text_input("Newborn / Child Name *", key="nb_name")
            b_date = nc2.date_input("Birth Date", value=date.today(), max_value=date.today(), key="nb_bdate")
            b_wt = nc3.number_input("Birth Weight (kg)", min_value=0.5, max_value=6.0, value=2.9, step=0.05, key="nb_wt")
            nc4, nc5 = st.columns(2)
            c_gen = nc4.selectbox("Gender", ["Female", "Male", "Other"], key="nb_gen")
            d_place = nc5.text_input("Delivery Place", value=user.get("assigned_phc") or "PHC / Hospital", key="nb_place")
            apgar = st.text_input("Birth & Feeding Notes", key="nb_notes")
            if st.button("Register Newborn & Schedule Vaccines", type="primary", key="btn_reg_nb"):
                ok, msg = register_newborn(m_sel["id"], c_name, b_date.isoformat(), b_wt, c_gen, d_place, apgar, user["id"])
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

    with get_connection() as conn:
        newborns = [
            dict(r)
            for r in conn.execute(
                """
                SELECT nb.*, m.full_name AS mother_name
                FROM newborn_records nb
                JOIN patients m ON nb.mother_patient_id = m.id
                ORDER BY nb.id DESC
                """
            ).fetchall()
        ]
        growth = [dict(r) for r in conn.execute("SELECT * FROM child_health_records ORDER BY measurement_date DESC").fetchall()]

    if newborns:
        st.dataframe(pd.DataFrame(newborns)[["newborn_uid", "child_name", "mother_name", "birth_date", "birth_weight_kg", "gender", "delivery_place"]], use_container_width=True, hide_index=True)
        sel_nb = st.selectbox("Log Growth & Milestone Check", newborns, format_func=lambda n: f"{n['newborn_uid']} — {n['child_name']}", key="gr_nb_sel")
        gc1, gc2, gc3 = st.columns(3)
        ht = gc1.number_input("Height / Length (cm)", min_value=30.0, max_value=150.0, value=54.0, step=0.5, key="gr_ht")
        wt = gc2.number_input("Weight (kg)", min_value=1.0, max_value=40.0, value=3.8, step=0.1, key="gr_wt")
        ms = gc3.text_input("Developmental Milestones", value="Age-appropriate response", key="gr_ms")
        if st.button("Save Growth Check", key="btn_save_growth"):
            with get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO child_health_records (newborn_id, measurement_date, height_cm, weight_kg, milestone_notes, recorded_by, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (sel_nb["id"], date.today().isoformat(), ht, wt, ms, user["id"], utc_now()),
                )
            st.success("Growth measurement saved.")
            st.rerun()
    if growth:
        st.caption("Recent Child Growth Measurements")
        st.dataframe(pd.DataFrame(growth)[["measurement_date", "height_cm", "weight_kg", "milestone_notes"]], use_container_width=True, hide_index=True)


def _render_vaccination_tab(user: dict) -> None:
    st.subheader("💉 Smart Vaccination Tracking (Indian UIP Schedule)")
    st.caption("Vaccinations may only be marked Completed after explicit confirmation by an authorized ASHA Worker, Doctor, or Admin.")
    with get_connection() as conn:
        vacs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT v.*, p.full_name AS child_name
                FROM vaccinations v
                LEFT JOIN patients p ON v.patient_id = p.id
                ORDER BY CASE WHEN v.status='Missed' THEN 0 WHEN v.status='Scheduled' THEN 1 ELSE 2 END, v.due_date ASC
                """
            ).fetchall()
        ]
    if not vacs:
        st.info("No vaccination records yet.")
        return

    missed = [v for v in vacs if v["status"] == "Missed"]
    if missed:
        st.error(f"⚠️ {len(missed)} Missed Immunization Dose(s) require urgent follow-up!")

    st.dataframe(pd.DataFrame(vacs)[["id", "child_name", "vaccine_name", "dose_label", "due_date", "status", "completed_date"]], use_container_width=True, hide_index=True)

    pending_vacs = [v for v in vacs if v["status"] in ("Scheduled", "Missed", "Rescheduled")]
    if pending_vacs:
        sel_v = st.selectbox(
            "Confirm Completed Dose",
            pending_vacs,
            format_func=lambda v: f"#{v['id']} · {v['child_name']} — {v['vaccine_name']} ({v['status']}, Due {v['due_date']})",
            key="vac_confirm_sel",
        )
        if st.button("✅ Confirm Dose Administered", type="primary", key="btn_confirm_vac"):
            ok, msg = confirm_vaccination(sel_v["id"], user=user)
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)


def _render_followups_tab(user: dict) -> None:
    st.subheader("📅 Smart Follow-Up & Reminder System")
    sms_ok, sms_msg = get_sms_configuration_status()
    if sms_ok:
        st.success(sms_msg)
    else:
        st.info(f"📱 {sms_msg}")

    # Persistent status banner for last SMS send attempt
    last_sms = st.session_state.pop("sms_last_status", None)
    if last_sms:
        ok_last, msg_last = last_sms
        if ok_last:
            st.success(f"✅ {msg_last}")
        else:
            st.error(f"⚠️ {msg_last}")

    # Interactive SMS Reminder Composer when user clicks "Send SMS"
    sms_fu = st.session_state.get("sms_compose_fu")
    if sms_fu:
        with st.container(border=True):
            st.markdown(f"#### 📱 Send SMS Reminder — {sms_fu['patient_name']} ({sms_fu['category']})")
            sc1, sc2 = st.columns([1.2, 2.2])
            target_mob = sc1.text_input(
                "Beneficiary 10-digit Mobile *",
                value=sms_fu.get("patient_mobile") or "",
                placeholder="e.g. 9845011111",
                key="sms_comp_mobile",
            )
            default_txt = (
                f"AshaCare Reminder: {sms_fu['category']} check-up for {sms_fu['patient_name']} "
                f"due on {sms_fu['due_date']}. Please contact your ASHA worker."
            )
            sms_text = sc2.text_area("SMS Message (max 160 chars)", value=default_txt[:160], max_chars=160, key="sms_comp_msg")
            sb1, sb2, _ = st.columns([1.2, 1.0, 2.0])
            if sb1.button("🚀 Send SMS Now", type="primary", use_container_width=True, key="btn_sms_confirm_send"):
                ok_s, msg_s = send_followup_sms(target_mob, sms_text, user["id"])
                st.session_state["sms_last_status"] = (ok_s, msg_s)
                if ok_s:
                    st.session_state["sms_compose_fu"] = None
                st.rerun()
            if sb2.button("Cancel", use_container_width=True, key="btn_sms_cancel"):
                st.session_state["sms_compose_fu"] = None
                st.rerun()

    patients = list_patients(user)
    with st.expander("➕ Schedule New Follow-Up Task"):
        if patients:
            fp = st.selectbox("Patient", patients, format_func=lambda p: f"{p['patient_uid']} — {p['full_name']}", key="fu_pat")
            fc1, fc2, fc3 = st.columns(3)
            f_cat = fc1.selectbox("Category", ["Antenatal", "Postnatal", "Newborn", "Vaccination", "General"], key="fu_cat")
            f_due = fc2.date_input("Due Date", value=date.today(), key="fu_due")
            f_prio = fc3.selectbox("Priority", ["Normal", "High"], key="fu_prio")
            f_notes = st.text_input("Notes", key="fu_notes")
            if st.button("Create Follow-Up", type="primary", key="btn_add_fu"):
                with get_connection() as conn:
                    conn.execute(
                        """
                        INSERT INTO follow_up_schedules (patient_id, assigned_asha_id, category, due_date, status, priority, notes, created_at, updated_at)
                        VALUES (?, ?, ?, ?, 'Pending', ?, ?, ?, ?)
                        """,
                        (fp["id"], user["id"], f_cat, f_due.isoformat(), f_prio, f_notes, utc_now(), utc_now()),
                    )
                st.success("Follow-up scheduled.")
                st.rerun()

    with get_connection() as conn:
        fus = [
            dict(r)
            for r in conn.execute(
                """
                SELECT fs.*, p.full_name AS patient_name, p.city_village, p.mobile AS patient_mobile
                FROM follow_up_schedules fs
                JOIN patients p ON fs.patient_id = p.id
                ORDER BY fs.due_date ASC
                """
            ).fetchall()
        ]
    if not fus:
        st.info("No follow-ups scheduled.")
        return

    today_str = date.today().isoformat()
    for fu in fus:
        c1, c2, c3, c4 = st.columns([3.2, 1.1, 1.0, 1.1])
        tag = "🔴 Overdue" if (fu["status"] == "Overdue" or (fu["status"] == "Pending" and fu["due_date"] < today_str)) else ("🟡 Today" if fu["due_date"] == today_str else f"📌 {fu['status']}")
        c1.markdown(f"**{tag}** · **{fu['patient_name']}** ({fu['category']}) — Due: `{fu['due_date']}`  \n{fu['notes']}")
        if fu["status"] != "Completed":
            if c2.button("Complete Visit", key=f"fu_done_{fu['id']}"):
                with get_connection() as conn:
                    conn.execute("UPDATE follow_up_schedules SET status='Completed', updated_at=? WHERE id=?", (utc_now(), fu["id"]))
                    conn.execute(
                        "INSERT INTO home_visits (follow_up_id, patient_id, asha_id, visit_date, visit_type, observations, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (fu["id"], fu["patient_id"], user["id"], today_str, fu["category"], fu["notes"] or "Follow-up visit completed.", utc_now()),
                    )
                st.rerun()
            if c3.button("+3 Days", key=f"fu_resch_{fu['id']}"):
                new_due = (date.fromisoformat(fu["due_date"]) + __import__("datetime").timedelta(days=3)).isoformat()
                with get_connection() as conn:
                    conn.execute("UPDATE follow_up_schedules SET status='Rescheduled', due_date=?, updated_at=? WHERE id=?", (new_due, utc_now(), fu["id"]))
                st.rerun()
            if c4.button("📱 Send SMS", key=f"fu_sms_{fu['id']}"):
                st.session_state["sms_compose_fu"] = fu
                st.rerun()

"""Phase 7: Smart Analytics Dashboard, Explainable Insights & PDF/CSV Reports UI."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from services.i18n import dir_attr, t
from services.insights_service import generate_smart_insights, summarize_patient_history
from services.patient_service import list_patients
from services.pdf_service import (
    REPORT_TYPES,
    generate_branded_pdf_bytes,
    generate_csv_bytes,
    get_report_dataframe,
)


def render_insights_and_reports_page(user: dict) -> None:
    """Render Phase 7 analytics charts, explainable alerts, and PDF/CSV exports."""
    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:22px 28px;" dir="{dir_attr()}">
            <div class="asha-hero-badge">📊 {t('nav_insights')}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 6px 0;">{t('insights_title')}</h2>
            <p style="color:#DCE8F5;margin:0;">
                Live SQLite healthcare analytics, explainable rule-based risk &amp; coverage insights,
                and downloadable PDF/CSV reports for ASHA Workers, Doctors, and Administrators.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    insights = generate_smart_insights(user)
    t_charts, t_insights, t_reports = st.tabs([f"📈 {t('tab_analytics')}", f"🧠 {t('tab_insights')}", f"📄 {t('tab_reports')}"])

    with t_charts:
        _render_charts_tab(insights)
    with t_insights:
        _render_insights_tab(user, insights)
    with t_reports:
        _render_reports_tab(user)


def _render_charts_tab(insights: dict) -> None:
    period = st.radio("Activity Aggregation Period", ["Monthly", "Weekly"], horizontal=True, key="chart_period")
    c1, c2 = st.columns(2, gap="medium")

    p_df = insights["patients_df"]
    with c1:
        st.subheader(f"{period} Patient Registrations")
        if not p_df.empty and p_df["registration_date"].notna().any():
            dt_ser = pd.to_datetime(p_df["registration_date"], errors="coerce").dropna()
            freq = "M" if period == "Monthly" else "W"
            grouped = dt_ser.dt.to_period(freq).astype(str).value_counts().sort_index().reset_index()
            grouped.columns = ["Period", "Registrations"]
            fig = px.bar(grouped, x="Period", y="Registrations", color_discrete_sequence=["#F2A541"])
            fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No patient registration dates available yet.")

    with c2:
        st.subheader("Village-wise Beneficiary Distribution")
        v_stats = insights["village_stats"]
        if v_stats:
            vdf = pd.DataFrame(v_stats)
            fig2 = px.bar(vdf, x="village", y="total_patients", color="vaccine_coverage_pct", color_continuous_scale=["#F07870", "#F2A541", "#63C7C0"])
            fig2.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No village records yet.")

    c3, c4 = st.columns(2, gap="medium")
    with c3:
        st.subheader("Child Vaccination Coverage Status")
        vac_df = insights["vacs_df"]
        if not vac_df.empty:
            vc = vac_df["status"].value_counts().reset_index()
            vc.columns = ["Status", "Count"]
            fig3 = px.pie(
                vc,
                names="Status",
                values="Count",
                hole=0.45,
                color="Status",
                color_discrete_map={"Completed": "#63C7C0", "Scheduled": "#F2A541", "Missed": "#F07870", "Rescheduled": "#14243A"},
            )
            fig3.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.info("No vaccination records yet.")

    with c4:
        st.subheader("Follow-Up & Maternal Review Status")
        fu_df = insights["fu_df"]
        if not fu_df.empty:
            fc = fu_df["status"].value_counts().reset_index()
            fc.columns = ["Status", "Count"]
            fig4 = px.bar(fc, x="Status", y="Count", color="Status", color_discrete_map={"Completed": "#63C7C0", "Pending": "#F2A541", "Overdue": "#F07870", "Rescheduled": "#14243A"})
            fig4.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)", showlegend=False)
            st.plotly_chart(fig4, use_container_width=True)
        else:
            st.info("No follow-ups recorded yet.")


def _render_insights_tab(user: dict, insights: dict) -> None:
    st.subheader("🧠 Explainable Healthcare & Coverage Alerts")
    st.caption("Every alert states the exact database rule that generated it—no opaque black-box diagnoses.")

    alerts = insights["alerts"]
    if not alerts:
        st.success("All tracked follow-ups, vaccinations, and maternal records are up to date!")
    else:
        for al in alerts:
            color = "#D9534B" if al["severity"] in ("Critical", "High") else "#E0891E"
            st.markdown(
                f"""
                <div class="asha-story-card" style="padding:14px 18px;margin-bottom:10px;border-left:6px solid {color};">
                    <div style="font-weight:700;color:#14243A;">[{al['severity']}] {al['category']} — {al['title']}</div>
                    <div style="font-size:0.9rem;color:#4E5D73;margin-top:4px;">{al['explanation']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("🏘️ Village Coverage Summary")
        if insights["village_stats"]:
            st.dataframe(pd.DataFrame(insights["village_stats"]), use_container_width=True, hide_index=True)
    with c2:
        st.subheader("👩‍⚕️ ASHA Worker Activity Summary")
        if insights["asha_activity"]:
            st.dataframe(pd.DataFrame(insights["asha_activity"]), use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("📋 Authorized Patient Visit History Summary")
    pats = list_patients(user)
    if pats:
        sel_p = st.selectbox("Select Patient", pats, format_func=lambda p: f"{p['patient_uid']} — {p['full_name']}", key="ins_pat_sel")
        if sel_p:
            st.markdown(summarize_patient_history(sel_p["id"]))


def _render_reports_tab(user: dict) -> None:
    st.subheader("📄 Branded PDF & CSV Report Export")
    if user.get("role") not in ("asha_worker", "doctor", "admin"):
        st.error("Only authorized staff may export reports.")
        return

    rep_type = st.selectbox("Select Report Type", REPORT_TYPES, key="rep_type_sel")
    df = get_report_dataframe(rep_type, user)
    st.caption(f"Live Database Preview — **{len(df)}** record(s)")
    st.dataframe(df, use_container_width=True, hide_index=True)

    b1, b2 = st.columns(2)
    pdf_bytes = generate_branded_pdf_bytes(rep_type, df, user)
    csv_bytes = generate_csv_bytes(df, user, rep_type)
    slug = rep_type.lower().replace(" ", "_")

    b1.download_button(
        label="⬇️ Download Branded PDF Report",
        data=pdf_bytes,
        file_name=f"ashacare_{slug}.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )
    b2.download_button(
        label="⬇️ Download CSV Spreadsheet",
        data=csv_bytes,
        file_name=f"ashacare_{slug}.csv",
        mime="text/csv",
        use_container_width=True,
    )

"""Explainable Smart Insights & Analytics service backed by real SQLite database records."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from database.db import get_connection


def generate_smart_insights(user: dict[str, Any], db_path: str | Path | None = None) -> dict[str, Any]:
    """Run explainable rule-based healthcare analytics on live SQLite records."""
    today = date.today()
    today_iso = today.isoformat()
    alerts: list[dict[str, str]] = []

    with get_connection(db_path) as conn:
        # 1. Overdue follow-ups
        overdue_rows = conn.execute(
            """
            SELECT fs.*, p.full_name, p.patient_uid, p.city_village
            FROM follow_up_schedules fs
            JOIN patients p ON fs.patient_id = p.id
            WHERE fs.status = 'Overdue' OR (fs.status IN ('Pending', 'Rescheduled') AND fs.due_date < ?)
            ORDER BY fs.due_date ASC
            """,
            (today_iso,),
        ).fetchall()
        for r in overdue_rows:
            days = (today - date.fromisoformat(r["due_date"])).days
            alerts.append(
                {
                    "severity": "High",
                    "category": "Overdue Follow-Up",
                    "title": f"{r['full_name']} ({r['patient_uid']}) — {r['category']} Visit Overdue",
                    "explanation": f"Rule Trigger: Follow-up due on {r['due_date']} ({max(1, days)} day(s) overdue) with status '{r['status']}'. Notes: {r['notes'] or 'None'}",
                }
            )

        # 2. Missed vaccinations
        missed_vacs = conn.execute(
            """
            SELECT v.*, p.full_name, p.patient_uid, p.city_village
            FROM vaccinations v
            JOIN patients p ON v.patient_id = p.id
            WHERE v.status = 'Missed' OR (v.status = 'Scheduled' AND v.due_date < ?)
            ORDER BY v.due_date ASC
            """,
            (today_iso,),
        ).fetchall()
        for v in missed_vacs:
            days = (today - date.fromisoformat(v["due_date"])).days
            alerts.append(
                {
                    "severity": "High",
                    "category": "Missed Vaccination",
                    "title": f"{v['full_name']} — Missed {v['vaccine_name']} ({v['dose_label']})",
                    "explanation": f"Rule Trigger: Dose due on {v['due_date']} ({max(1, days)} day(s) past due) and not yet confirmed completed.",
                }
            )

        # 3. Maternal records needing medical review or incomplete ANC
        preg_rows = conn.execute(
            """
            SELECT pr.*, p.full_name, p.patient_uid,
                   (SELECT COUNT(*) FROM antenatal_visits av WHERE av.pregnancy_id = pr.id) AS anc_count
            FROM pregnancy_records pr
            JOIN patients p ON pr.patient_id = p.id
            WHERE pr.delivery_date = ''
            """
        ).fetchall()
        for pr in preg_rows:
            if pr["review_status"] == "Needs Medical Review":
                alerts.append(
                    {
                        "severity": "Critical",
                        "category": "Maternal Screening Review",
                        "title": f"{pr['full_name']} ({pr['mother_uid']}) — Medical Officer Review Needed",
                        "explanation": f"Rule Trigger: Documented screening criteria flagged during ANC check-up: {pr['warning_indicators']}.",
                    }
                )
            if pr["anc_count"] == 0:
                alerts.append(
                    {
                        "severity": "Medium",
                        "category": "Incomplete Maternal Record",
                        "title": f"{pr['full_name']} ({pr['mother_uid']}) — No ANC Visits Recorded",
                        "explanation": "Rule Trigger: Active pregnancy record has 0 logged antenatal check-up visits.",
                    }
                )

        # 4. Village-wise coverage & low vaccination coverage areas
        village_stats = [
            dict(r)
            for r in conn.execute(
                """
                SELECT COALESCE(NULLIF(p.city_village, ''), 'Unspecified') AS village,
                       COUNT(DISTINCT p.id) AS total_patients,
                       COUNT(DISTINCT pr.id) AS active_pregnancies,
                       COUNT(DISTINCT v.id) AS total_vaccines,
                       SUM(CASE WHEN v.status = 'Completed' THEN 1 ELSE 0 END) AS completed_vaccines
                FROM patients p
                LEFT JOIN pregnancy_records pr ON pr.patient_id = p.id AND pr.delivery_date = ''
                LEFT JOIN vaccinations v ON v.patient_id = p.id
                GROUP BY village
                ORDER BY total_patients DESC
                """
            ).fetchall()
        ]
        for vs in village_stats:
            tot_v = vs["total_vaccines"] or 0
            comp_v = vs["completed_vaccines"] or 0
            cov = round((comp_v / tot_v) * 100, 1) if tot_v > 0 else 100.0
            vs["vaccine_coverage_pct"] = cov
            if tot_v > 0 and cov < 80.0:
                alerts.append(
                    {
                        "severity": "Medium",
                        "category": "Low Vaccination Coverage",
                        "title": f"{vs['village']} — Vaccination Coverage at {cov}%",
                        "explanation": f"Rule Trigger: Only {comp_v} of {tot_v} scheduled doses completed (<80% target) in {vs['village']}.",
                    }
                )

        # 5. ASHA worker activity summary
        asha_activity = [
            dict(r)
            for r in conn.execute(
                """
                SELECT u.full_name, u.asha_worker_id, COALESCE(l.district, '') AS district,
                       (SELECT COUNT(*) FROM patients p WHERE p.assigned_asha_id = u.id) AS patients_registered,
                       (SELECT COUNT(*) FROM home_visits hv WHERE hv.asha_id = u.id) AS home_visits_done,
                       (SELECT COUNT(*) FROM follow_up_schedules fs WHERE fs.assigned_asha_id = u.id AND fs.status IN ('Pending', 'Overdue')) AS open_followups
                FROM users u
                LEFT JOIN locations l ON u.location_id = l.id
                WHERE u.role = 'asha_worker'
                """
            ).fetchall()
        ]

        # Datasets for Plotly charts
        patients_df = pd.read_sql_query("SELECT registration_date, city_village, gender FROM patients", conn)
        vacs_df = pd.read_sql_query("SELECT status, vaccine_name FROM vaccinations", conn)
        fu_df = pd.read_sql_query("SELECT status, category, due_date FROM follow_up_schedules", conn)
        preg_df = pd.read_sql_query("SELECT review_status FROM pregnancy_records", conn)

    return {
        "alerts": alerts,
        "village_stats": village_stats,
        "asha_activity": asha_activity,
        "patients_df": patients_df,
        "vacs_df": vacs_df,
        "fu_df": fu_df,
        "preg_df": preg_df,
    }


def summarize_patient_history(patient_id: int, db_path: str | Path | None = None) -> str:
    """Produce a factual, structured summary of an authorized patient's visits and records."""
    with get_connection(db_path) as conn:
        pat = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not pat:
            return "Patient record not found."
        visits = conn.execute(
            "SELECT visit_date, visit_type, observations FROM home_visits WHERE patient_id = ? ORDER BY visit_date DESC",
            (patient_id,),
        ).fetchall()
        vacs = conn.execute(
            "SELECT vaccine_name, status, due_date FROM vaccinations WHERE patient_id = ?",
            (patient_id,),
        ).fetchall()
        cons = conn.execute(
            "SELECT consultation_date, observations, recommendations FROM consultations WHERE patient_id = ? ORDER BY consultation_date DESC",
            (patient_id,),
        ).fetchall()

    lines = [
        f"**Patient Summary: {pat['full_name']} ({pat['patient_uid']})**",
        f"- Age/Gender: {pat['age']} yrs / {pat['gender']} | Village: {pat['city_village'] or 'N/A'}, {pat['district'] or 'N/A'}",
        f"- Existing Conditions: {pat['existing_conditions'] or 'None'} | Allergies: {pat['allergies'] or 'None'}",
        f"- Home Visits Logged: {len(visits)}",
    ]
    for v in visits[:4]:
        lines.append(f"  - [{v['visit_date']}] {v['visit_type']}: {v['observations']}")
    if vacs:
        lines.append(f"- Vaccination Records ({len(vacs)}): " + ", ".join(f"{vc['vaccine_name']}={vc['status']}" for vc in vacs))
    if cons:
        lines.append(f"- Doctor Consultations ({len(cons)}): Latest [{cons[0]['consultation_date']}] {cons[0]['observations']}")
    return "\n".join(lines)

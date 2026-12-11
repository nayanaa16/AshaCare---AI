"""Branded PDF and CSV report generation service for AshaCare AI."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from fpdf import FPDF

from database.db import get_connection, log_audit

REPORT_TYPES = [
    "Patient Health Report",
    "Maternal Health Report",
    "Child Health Report",
    "Vaccination Report",
    "Follow-up Report",
    "ASHA Worker Monthly Activity",
    "Village-wise Statistics",
]


def _latin1_safe(value: Any) -> str:
    """Safely encode text for standard PDF core fonts without crashing on Unicode symbols."""
    text = str(value if value is not None else "")
    return text.encode("latin-1", errors="replace").decode("latin-1")


def get_report_dataframe(
    report_type: str,
    user: dict[str, Any],
    db_path: str | Path | None = None,
) -> pd.DataFrame:
    """Query live SQLite data for the requested report type."""
    role = user.get("role", "asha_worker")
    uid = int(user["id"])

    with get_connection(db_path) as conn:
        if report_type == "Patient Health Report":
            sql = """
                SELECT patient_uid AS ID, full_name AS Name, age AS Age, gender AS Gender,
                       city_village AS Village, district AS District, existing_conditions AS Conditions,
                       registration_date AS Registered
                FROM patients
            """
            if role == "asha_worker":
                sql += " WHERE assigned_asha_id = ?"
                return pd.read_sql_query(sql + " ORDER BY id DESC", conn, params=(uid,))
            return pd.read_sql_query(sql + " ORDER BY id DESC", conn)

        if report_type == "Maternal Health Report":
            return pd.read_sql_query(
                """
                SELECT pr.mother_uid AS Mother_ID, p.full_name AS Name, p.age AS Age,
                       pr.lmp_date AS LMP, pr.edd_date AS EDD, pr.assigned_phc AS PHC,
                       pr.review_status AS Review_Status, pr.warning_indicators AS Warnings
                FROM pregnancy_records pr
                JOIN patients p ON pr.patient_id = p.id
                ORDER BY pr.id DESC
                """,
                conn,
            )

        if report_type == "Child Health Report":
            return pd.read_sql_query(
                """
                SELECT nb.newborn_uid AS Newborn_ID, nb.child_name AS Child_Name,
                       m.full_name AS Mother, nb.birth_date AS Birth_Date,
                       nb.birth_weight_kg AS Birth_Wt_Kg, nb.delivery_place AS Place
                FROM newborn_records nb
                JOIN patients m ON nb.mother_patient_id = m.id
                ORDER BY nb.id DESC
                """,
                conn,
            )

        if report_type == "Vaccination Report":
            return pd.read_sql_query(
                """
                SELECT p.full_name AS Child_Name, v.vaccine_name AS Vaccine,
                       v.dose_label AS Dose, v.due_date AS Due_Date,
                       v.status AS Status, v.completed_date AS Completed_Date
                FROM vaccinations v
                LEFT JOIN patients p ON v.patient_id = p.id
                ORDER BY v.due_date ASC
                """,
                conn,
            )

        if report_type == "Follow-up Report":
            return pd.read_sql_query(
                """
                SELECT p.full_name AS Patient, fs.category AS Category,
                       fs.due_date AS Due_Date, fs.status AS Status,
                       fs.priority AS Priority, fs.notes AS Notes
                FROM follow_up_schedules fs
                JOIN patients p ON fs.patient_id = p.id
                ORDER BY fs.due_date ASC
                """,
                conn,
            )

        if report_type == "ASHA Worker Monthly Activity":
            return pd.read_sql_query(
                """
                SELECT u.full_name AS ASHA_Name, u.asha_worker_id AS ASHA_ID,
                       COALESCE(l.district, '') AS District,
                       (SELECT COUNT(*) FROM patients p WHERE p.assigned_asha_id = u.id) AS Patients,
                       (SELECT COUNT(*) FROM home_visits hv WHERE hv.asha_id = u.id) AS Home_Visits,
                       (SELECT COUNT(*) FROM follow_up_schedules fs WHERE fs.assigned_asha_id = u.id AND fs.status='Completed') AS Completed_Followups
                FROM users u
                LEFT JOIN locations l ON u.location_id = l.id
                WHERE u.role = 'asha_worker'
                """,
                conn,
            )

        # Village-wise Statistics
        return pd.read_sql_query(
            """
            SELECT COALESCE(NULLIF(p.city_village, ''), 'Unspecified') AS Village,
                   p.district AS District,
                   COUNT(DISTINCT p.id) AS Total_Patients,
                   COUNT(DISTINCT pr.id) AS Pregnancies,
                   COUNT(DISTINCT v.id) AS Total_Vaccines
            FROM patients p
            LEFT JOIN pregnancy_records pr ON pr.patient_id = p.id
            LEFT JOIN vaccinations v ON v.patient_id = p.id
            GROUP BY Village, p.district
            ORDER BY Total_Patients DESC
            """,
            conn,
        )


def generate_branded_pdf_bytes(
    report_type: str,
    df: pd.DataFrame,
    user: dict[str, Any],
    db_path: str | Path | None = None,
) -> bytes:
    """Generate a branded AshaCare AI PDF report with header, metadata, and formatted table."""
    if user.get("role") not in ("asha_worker", "doctor", "admin"):
        raise PermissionError("Unauthorized user cannot export reports.")

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    # Midnight Navy header bar
    pdf.set_fill_color(20, 36, 58)
    pdf.rect(0, 0, 297, 26, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(12, 6)
    pdf.cell(0, 8, _latin1_safe("AshaCare AI - Connected India Smart Community Healthcare"), ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(12)
    pdf.set_text_color(99, 199, 192)
    pdf.cell(0, 6, _latin1_safe(f"Report: {report_type} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"), ln=True)

    pdf.set_text_color(20, 36, 58)
    pdf.set_xy(12, 30)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.cell(
        0,
        6,
        _latin1_safe(f"Exported By: {user.get('full_name')} ({user.get('role')}) | District: {user.get('district') or 'All'} | Records: {len(df)}"),
        ln=True,
    )
    pdf.ln(3)

    if df.empty:
        pdf.set_font("Helvetica", "I", 11)
        pdf.cell(0, 10, "No records found for the selected report criteria.", ln=True)
    else:
        cols = list(df.columns)[:8]
        col_w = max(25.0, min(55.0, 273.0 / max(1, len(cols))))
        pdf.set_fill_color(242, 165, 65)
        pdf.set_text_color(20, 36, 58)
        pdf.set_font("Helvetica", "B", 8.5)
        for col in cols:
            pdf.cell(col_w, 8, _latin1_safe(col)[:22], border=1, fill=True)
        pdf.ln()

        pdf.set_font("Helvetica", "", 8)
        for idx, row in df.head(80).iterrows():
            fill = idx % 2 == 1
            pdf.set_fill_color(250, 248, 242) if fill else pdf.set_fill_color(255, 255, 255)
            for col in cols:
                val = _latin1_safe(row[col])[:26]
                pdf.cell(col_w, 7, val, border=1, fill=fill)
            pdf.ln()

    log_audit("REPORT_EXPORTED_PDF", user_id=user.get("id"), entity_type="reports", entity_id=report_type, db_path=db_path)
    raw_out = pdf.output()
    return bytes(raw_out) if isinstance(raw_out, (bytes, bytearray)) else str(raw_out).encode("latin-1")


def generate_csv_bytes(df: pd.DataFrame, user: dict[str, Any], report_type: str, db_path: str | Path | None = None) -> bytes:
    """Export report dataframe to UTF-8 CSV bytes with audit logging."""
    if user.get("role") not in ("asha_worker", "doctor", "admin"):
        raise PermissionError("Unauthorized user cannot export reports.")
    log_audit("REPORT_EXPORTED_CSV", user_id=user.get("id"), entity_type="reports", entity_id=report_type, db_path=db_path)
    return df.to_csv(index=False).encode("utf-8")

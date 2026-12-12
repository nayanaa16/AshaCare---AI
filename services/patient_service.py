"""Backend services for Patients, Maternal Health, Child Health, Vaccinations, Follow-ups, and Offline Sync."""

from __future__ import annotations

import io
import json
import os
import re
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import qrcode

from database.db import get_connection, log_audit, utc_now

UPLOADS_DIR = Path(__file__).resolve().parent.parent / "uploads"

# Configurable official Indian Universal Immunization Programme (UIP) baseline schedule
INDIAN_IMMUNIZATION_SCHEDULE: list[tuple[str, str, int]] = [
    ("BCG", "At Birth", 0),
    ("OPV-0", "At Birth", 0),
    ("Hepatitis B (Birth Dose)", "At Birth", 0),
    ("Pentavalent-1 & OPV-1 & RVV-1", "6 Weeks", 42),
    ("Pentavalent-2 & OPV-2 & RVV-2", "10 Weeks", 70),
    ("Pentavalent-3 & OPV-3 & fIPV-2", "14 Weeks", 98),
    ("MR-1 (Measles-Rubella)", "9 Months", 270),
    ("DPT Booster-1 & MR-2", "16–24 Months", 485),
]


def generate_patient_qr_bytes(patient: dict[str, Any]) -> bytes:
    """Generate a PNG QR code for a patient's summary ID card."""
    payload = {
        "patient_uid": patient.get("patient_uid"),
        "name": patient.get("full_name"),
        "village": patient.get("city_village"),
        "district": patient.get("district"),
        "state": patient.get("state"),
    }
    img = qrcode.make(json.dumps(payload, ensure_ascii=False))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _next_uid(conn, table: str, col: str, prefix: str) -> str:
    year = date.today().year
    row = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()
    seq = (row["c"] if row else 0) + 1
    candidate = f"{prefix}-{year}-{seq:04d}"
    while conn.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (candidate,)).fetchone():
        seq += 1
        candidate = f"{prefix}-{year}-{seq:04d}"
    return candidate


def register_patient(
    data: dict[str, Any],
    user_id: int,
    offline_mode: bool = False,
    db_path: str | Path | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Register a new beneficiary with duplicate check and optional offline sync queue."""
    full_name = (data.get("full_name") or "").strip()
    if len(full_name) < 2:
        return False, "Patient full name must be at least 2 characters.", None
    gender = data.get("gender") or "Female"
    if gender not in ("Female", "Male", "Other"):
        return False, "Invalid gender selection.", None
    if not data.get("consent_recorded", True):
        return False, "Patient consent must be recorded before saving.", None

    mobile = re.sub(r"\D", "", data.get("mobile") or "")
    if len(mobile) == 12 and mobile.startswith("91"):
        mobile = mobile[2:]
    dob = (data.get("date_of_birth") or "").strip()
    age = int(data.get("age") or 0)
    village = (data.get("city_village") or "").strip()

    if offline_mode:
        client_uuid = str(uuid.uuid4())
        payload = dict(data)
        payload["mobile"] = mobile
        payload["client_record_uuid"] = client_uuid
        with get_connection(db_path) as conn:
            conn.execute(
                """
                INSERT INTO sync_queue (client_record_uuid, entity_type, payload_json, status, created_by, created_at)
                VALUES (?, 'patient', ?, 'pending', ?, ?)
                """,
                (client_uuid, json.dumps(payload, ensure_ascii=False), user_id, utc_now()),
            )
        return True, f"Saved offline to Pending Sync Queue ({client_uuid[:8]}). Sync when online.", None

    now = utc_now()
    with get_connection(db_path) as conn:
        # Duplicate prevention: same name + mobile OR same name + DOB + village
        dup = None
        if mobile:
            dup = conn.execute(
                "SELECT patient_uid FROM patients WHERE lower(full_name) = lower(?) AND mobile = ?",
                (full_name, mobile),
            ).fetchone()
        if not dup and dob and village:
            dup = conn.execute(
                "SELECT patient_uid FROM patients WHERE lower(full_name) = lower(?) AND date_of_birth = ? AND lower(city_village) = lower(?)",
                (full_name, dob, village),
            ).fetchone()
        if dup:
            return False, f"Possible duplicate patient found (Existing ID: {dup['patient_uid']}).", None

        p_uid = _next_uid(conn, "patients", "patient_uid", "PAT")
        reg_date = (data.get("registration_date") or date.today().isoformat()).strip()
        cur = conn.execute(
            """
            INSERT INTO patients (
                patient_uid, full_name, date_of_birth, age, gender, mobile,
                address, state, district, taluk_block, city_village, pin_code,
                family_code, emergency_contact, blood_group, medical_history,
                allergies, existing_conditions, consent_recorded, assigned_asha_id,
                sync_status, registration_date, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 'synced', ?, ?)
            """,
            (
                p_uid,
                full_name,
                dob,
                age,
                gender,
                mobile,
                (data.get("address") or "").strip(),
                (data.get("state") or "").strip(),
                (data.get("district") or "").strip(),
                (data.get("taluk_block") or "").strip(),
                village,
                (data.get("pin_code") or "").strip(),
                (data.get("family_code") or "").strip(),
                (data.get("emergency_contact") or "").strip(),
                (data.get("blood_group") or "").strip(),
                (data.get("medical_history") or "").strip(),
                (data.get("allergies") or "").strip(),
                (data.get("existing_conditions") or "").strip(),
                data.get("assigned_asha_id") or user_id,
                reg_date,
                now,
            ),
        )
        new_id = cur.lastrowid
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (new_id,)).fetchone()

    log_audit("PATIENT_REGISTERED", user_id=user_id, entity_type="patients", entity_id=p_uid, db_path=db_path)
    return True, f"Patient registered successfully with ID {p_uid}.", dict(row)


def sync_pending_records(user_id: int, db_path: str | Path | None = None) -> tuple[int, int, list[str]]:
    """Synchronize queued offline records idempotently (preventing duplicate syncs)."""
    synced_count = 0
    failed_count = 0
    notes: list[str] = []
    with get_connection(db_path) as conn:
        pending = conn.execute(
            "SELECT * FROM sync_queue WHERE status = 'pending' ORDER BY id ASC"
        ).fetchall()
    for item in pending:
        payload = json.loads(item["payload_json"])
        if item["entity_type"] == "patient":
            ok, msg, _ = register_patient(payload, user_id=user_id, offline_mode=False, db_path=db_path)
            with get_connection(db_path) as conn:
                if ok or "duplicate" in msg.lower():
                    conn.execute(
                        "UPDATE sync_queue SET status = 'synced', synced_at = ? WHERE id = ?",
                        (utc_now(), item["id"]),
                    )
                    synced_count += 1
                    notes.append(f"Record {item['client_record_uuid'][:8]}: {msg}")
                else:
                    conn.execute("UPDATE sync_queue SET status = 'failed' WHERE id = ?", (item["id"],))
                    failed_count += 1
                    notes.append(f"Record {item['client_record_uuid'][:8]} failed: {msg}")
    return synced_count, failed_count, notes


def list_patients(
    user: dict[str, Any],
    search: str = "",
    district_filter: str = "",
    gender_filter: str = "All",
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """List patients accessible to the user's role with search & filters."""
    clauses: list[str] = []
    params: list[Any] = []
    if user.get("role") == "asha_worker":
        clauses.append("assigned_asha_id = ?")
        params.append(user["id"])
    if search.strip():
        q = f"%{search.strip()}%"
        clauses.append("(full_name LIKE ? OR patient_uid LIKE ? OR mobile LIKE ? OR city_village LIKE ?)")
        params.extend([q, q, q, q])
    if district_filter and district_filter != "All":
        clauses.append("district = ?")
        params.append(district_filter)
    if gender_filter and gender_filter != "All":
        clauses.append("gender = ?")
        params.append(gender_filter)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM patients {where_sql} ORDER BY id DESC",
            tuple(params),
        ).fetchall()
    return [dict(r) for r in rows]


def update_patient(
    patient_id: int,
    updates: dict[str, Any],
    user: dict[str, Any],
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Update an existing patient record with authorization checks."""
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not row:
            return False, "Patient not found."
        if user.get("role") == "asha_worker" and row["assigned_asha_id"] != user["id"]:
            return False, "Unauthorized: You can only update your assigned patients."
        conn.execute(
            """
            UPDATE patients
            SET full_name = ?, age = ?, mobile = ?, address = ?, city_village = ?,
                emergency_contact = ?, blood_group = ?, medical_history = ?,
                allergies = ?, existing_conditions = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                (updates.get("full_name") or row["full_name"]).strip(),
                int(updates.get("age", row["age"] or 0)),
                (updates.get("mobile") or "").strip(),
                (updates.get("address") or "").strip(),
                (updates.get("city_village") or "").strip(),
                (updates.get("emergency_contact") or "").strip(),
                (updates.get("blood_group") or "").strip(),
                (updates.get("medical_history") or "").strip(),
                (updates.get("allergies") or "").strip(),
                (updates.get("existing_conditions") or "").strip(),
                utc_now(),
                patient_id,
            ),
        )
    log_audit("PATIENT_UPDATED", user_id=user["id"], entity_type="patients", entity_id=row["patient_uid"], db_path=db_path)
    return True, "Patient record updated."


def delete_patient(patient_id: int, user: dict[str, Any], db_path: str | Path | None = None) -> tuple[bool, str]:
    """Delete a patient record (Administrator or assigned ASHA only)."""
    if user.get("role") not in ("admin", "asha_worker"):
        return False, "Unauthorized: Only Administrators or assigned ASHA Workers can delete records."
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT patient_uid, assigned_asha_id FROM patients WHERE id = ?", (patient_id,)).fetchone()
        if not row:
            return False, "Patient record not found."
        if user.get("role") == "asha_worker" and row["assigned_asha_id"] != user["id"]:
            return False, "Unauthorized to delete another ASHA worker's patient."
        conn.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
    log_audit("PATIENT_DELETED", user_id=user["id"], entity_type="patients", entity_id=row["patient_uid"], db_path=db_path)
    return True, f"Deleted patient record {row['patient_uid']}."


def save_patient_document(
    patient_id: int,
    file_name: str,
    file_bytes: bytes,
    mime_type: str,
    notes: str,
    user_id: int,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Securely store an uploaded patient document with sanitized filename."""
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file_name).name)
    if not safe_name:
        return False, "Invalid file name."
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    stored = UPLOADS_DIR / f"pat_{patient_id}_{uuid.uuid4().hex[:8]}_{safe_name}"
    stored.write_bytes(file_bytes)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO medical_documents (patient_id, uploaded_by, file_name, stored_path, mime_type, notes, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (patient_id, user_id, safe_name, str(stored), mime_type, notes.strip(), utc_now()),
        )
    log_audit("DOCUMENT_UPLOADED", user_id=user_id, entity_type="patients", entity_id=str(patient_id), details={"file": safe_name}, db_path=db_path)
    return True, f"Document '{safe_name}' uploaded securely."


# ---------- Maternal Health ----------

def calculate_edd_and_weeks(lmp_iso: str) -> tuple[str, int]:
    """Calculate Estimated Delivery Date (Naegele's rule: +280 days) and gestational week."""
    lmp = date.fromisoformat(lmp_iso)
    edd = lmp + timedelta(days=280)
    days_pregnant = max(0, (date.today() - lmp).days)
    weeks = min(42, days_pregnant // 7)
    return edd.isoformat(), weeks


def evaluate_maternal_screening_flags(bp_str: str, hemoglobin: float | None, warning_text: str) -> list[str]:
    """Explainable rule-based screening indicators requiring Medical Officer review (NOT a diagnosis)."""
    flags: list[str] = []
    bp_match = re.match(r"^\s*(\d{2,3})\s*/\s*(\d{2,3})\s*$", bp_str or "")
    if bp_match:
        sys_bp, dia_bp = int(bp_match.group(1)), int(bp_match.group(2))
        if sys_bp >= 140 or dia_bp >= 90:
            flags.append(f"Screening Alert: BP {sys_bp}/{dia_bp} mmHg (>=140/90) — refer to PHC Medical Officer.")
    if hemoglobin is not None and hemoglobin > 0:
        if hemoglobin < 7.0:
            flags.append(f"Screening Alert: Hemoglobin {hemoglobin} g/dL (<7.0 severe anemia threshold) — urgent medical review.")
        elif hemoglobin < 10.0:
            flags.append(f"Screening Alert: Hemoglobin {hemoglobin} g/dL (<10.0) — monitor anemia & review at PHC.")
    if warning_text.strip():
        flags.append(f"Reported Warning Indicator: {warning_text.strip()} — clinical evaluation recommended.")
    return flags


def register_pregnancy(
    patient_id: int,
    lmp_date: str,
    relevant_history: str,
    assigned_phc: str,
    user_id: int,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Create a pregnancy record with auto-calculated EDD."""
    edd, _ = calculate_edd_and_weeks(lmp_date)
    now = utc_now()
    with get_connection(db_path) as conn:
        m_uid = _next_uid(conn, "pregnancy_records", "mother_uid", "MTH")
        conn.execute(
            """
            INSERT INTO pregnancy_records (
                mother_uid, patient_id, lmp_date, edd_date, pregnancy_reg_date,
                relevant_history, assigned_asha_id, assigned_phc, review_status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Routine', ?, ?)
            """,
            (m_uid, patient_id, lmp_date, edd, date.today().isoformat(), relevant_history.strip(), user_id, assigned_phc.strip(), now, now),
        )
    log_audit("PREGNANCY_REGISTERED", user_id=user_id, entity_type="pregnancy_records", entity_id=m_uid, db_path=db_path)
    return True, f"Pregnancy registered ({m_uid}). Estimated Delivery Date: {edd}."


def record_anc_visit(
    pregnancy_id: int,
    visit_date: str,
    bp: str,
    hemoglobin: float,
    weight_kg: float,
    observations: str,
    warning_notes: str,
    user_id: int,
    db_path: str | Path | None = None,
) -> tuple[bool, str, list[str]]:
    """Log an antenatal visit and flag screening indicators if criteria are met."""
    with get_connection(db_path) as conn:
        preg = conn.execute("SELECT * FROM pregnancy_records WHERE id = ?", (pregnancy_id,)).fetchone()
        if not preg:
            return False, "Pregnancy record not found.", []
        _, weeks = calculate_edd_and_weeks(preg["lmp_date"])
        flags = evaluate_maternal_screening_flags(bp, hemoglobin, warning_notes)
        flag_str = "; ".join(flags)
        now = utc_now()
        conn.execute(
            """
            INSERT INTO antenatal_visits (
                pregnancy_id, visit_date, gestational_week, blood_pressure,
                hemoglobin, weight_kg, observations, warning_flags, recorded_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (pregnancy_id, visit_date, weeks, bp.strip(), hemoglobin, weight_kg, observations.strip(), flag_str, user_id, now),
        )
        if flags:
            conn.execute(
                """
                UPDATE pregnancy_records
                SET warning_indicators = ?, review_status = 'Needs Medical Review', updated_at = ?
                WHERE id = ?
                """,
                (flag_str, now, pregnancy_id),
            )
            conn.execute(
                """
                INSERT INTO referrals (
                    patient_id, pregnancy_id, referred_by, target_facility,
                    reason, urgency, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'Urgent', 'Open', ?, ?)
                """,
                (preg["patient_id"], pregnancy_id, user_id, preg["assigned_phc"] or "Assigned PHC", flag_str, now, now),
            )
    return True, "Antenatal visit recorded.", flags


# ---------- Newborn, Child & Vaccinations ----------

def register_newborn(
    mother_patient_id: int,
    child_name: str,
    birth_date: str,
    birth_weight_kg: float,
    gender: str,
    delivery_place: str,
    apgar_notes: str,
    user_id: int,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Register a newborn linked to mother and auto-generate Indian immunization schedule."""
    if not child_name.strip():
        return False, "Child name is required."
    bdate = date.fromisoformat(birth_date)
    now = utc_now()
    with get_connection(db_path) as conn:
        mother = conn.execute("SELECT * FROM patients WHERE id = ?", (mother_patient_id,)).fetchone()
        if not mother:
            return False, "Mother patient record not found."
        nb_uid = _next_uid(conn, "newborn_records", "newborn_uid", "NB")
        p_uid = _next_uid(conn, "patients", "patient_uid", "PAT")
        p_cur = conn.execute(
            """
            INSERT INTO patients (
                patient_uid, full_name, date_of_birth, age, gender, mobile,
                address, state, district, taluk_block, city_village, pin_code,
                family_code, emergency_contact, medical_history, consent_recorded,
                assigned_asha_id, sync_status, registration_date, updated_at
            )
            VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 'synced', ?, ?)
            """,
            (
                p_uid, child_name.strip(), birth_date, gender, mother["mobile"],
                mother["address"], mother["state"], mother["district"], mother["taluk_block"],
                mother["city_village"], mother["pin_code"], mother["family_code"],
                mother["mobile"], f"Newborn linked to mother {mother['patient_uid']}. Birth weight: {birth_weight_kg} kg.",
                user_id, date.today().isoformat(), now,
            ),
        )
        child_patient_id = p_cur.lastrowid
        nb_cur = conn.execute(
            """
            INSERT INTO newborn_records (
                newborn_uid, mother_patient_id, child_name, birth_date,
                birth_weight_kg, gender, delivery_place, apgar_notes,
                assigned_asha_id, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (nb_uid, mother_patient_id, child_name.strip(), birth_date, birth_weight_kg, gender, delivery_place.strip(), apgar_notes.strip(), user_id, now),
        )
        nb_id = nb_cur.lastrowid

        today_d = date.today()
        for v_name, dose_lbl, offset_days in INDIAN_IMMUNIZATION_SCHEDULE:
            due_d = bdate + timedelta(days=offset_days)
            status = "Missed" if due_d < today_d - timedelta(days=7) else "Scheduled"
            conn.execute(
                """
                INSERT INTO vaccinations (
                    newborn_id, patient_id, vaccine_name, dose_label, due_date,
                    status, notes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (nb_id, child_patient_id, v_name, dose_lbl, due_d.isoformat(), status, "Auto-scheduled per Indian UIP", now),
            )
    log_audit("NEWBORN_REGISTERED", user_id=user_id, entity_type="newborn_records", entity_id=nb_uid, db_path=db_path)
    return True, f"Newborn {child_name} registered ({nb_uid}) with Indian immunization schedule."


def confirm_vaccination(
    vaccination_id: int,
    user: dict[str, Any],
    completed_date: str | None = None,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Mark a vaccination completed only when confirmed by an authorized user."""
    if user.get("role") not in ("asha_worker", "doctor", "admin"):
        return False, "Unauthorized user cannot confirm vaccinations."
    c_date = completed_date or date.today().isoformat()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE vaccinations
            SET status = 'Completed', completed_date = ?, confirmed_by = ?
            WHERE id = ?
            """,
            (c_date, user["id"], vaccination_id),
        )
    log_audit("VACCINATION_CONFIRMED", user_id=user["id"], entity_type="vaccinations", entity_id=str(vaccination_id), db_path=db_path)
    return True, "Vaccination confirmed and recorded."


def _read_setting(key: str, default: str = "") -> str:
    """Read configuration from environment variables, Streamlit secrets, or local .env file."""
    if key in os.environ:
        return os.environ[key].strip()
    try:
        import streamlit as st
        sec_val = str(st.secrets.get(key, "")).strip()
        if sec_val:
            return sec_val
    except Exception:
        pass
    try:
        from dotenv import dotenv_values
        env_file = Path(__file__).resolve().parent.parent / ".env"
        if env_file.exists():
            file_val = str(dotenv_values(env_file).get(key) or "").strip()
            if file_val:
                return file_val
    except Exception:
        pass
    return default


def get_sms_configuration_status() -> tuple[bool, str]:
    """Return whether a real SMS provider is configured (never claim SMS sent otherwise)."""
    provider = _read_setting("SMS_PROVIDER")
    api_key = _read_setting("SMS_API_KEY")
    if provider and api_key:
        return True, f"SMS provider '{provider}' configured and ready for follow-up reminders."
    return False, "SMS Service Not Configured (add SMS_PROVIDER and SMS_API_KEY in Streamlit Secrets or .env). In-app reminders remain active."


def send_followup_sms(
    mobile: str,
    message: str,
    user_id: int,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Send a real SMS follow-up reminder via Fast2SMS or Twilio when configured."""
    provider = _read_setting("SMS_PROVIDER").lower()
    api_key = _read_setting("SMS_API_KEY")
    if not provider or not api_key:
        return False, "SMS Service Not Configured. Add SMS_PROVIDER and SMS_API_KEY in Streamlit Secrets or .env."

    digits = re.sub(r"\D", "", mobile or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10:
        return False, "Beneficiary does not have a valid 10-digit Indian mobile number."

    try:
        import requests

        if provider == "fast2sms":
            resp = requests.post(
                "https://www.fast2sms.com/dev/bulkV2",
                headers={"authorization": api_key, "Content-Type": "application/json"},
                json={"route": "q", "message": message[:160], "numbers": digits},
                timeout=10,
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            if resp.status_code == 200 and data.get("return", True):
                log_audit("SMS_REMINDER_SENT", user_id=user_id, entity_type="sms", entity_id=digits, details={"provider": "fast2sms"}, db_path=db_path)
                return True, f"SMS reminder sent to +91-{digits} via Fast2SMS."
            return False, f"Fast2SMS error (HTTP {resp.status_code}): {data.get('message', resp.text[:120])}"

        if provider == "twilio":
            sid = _read_setting("TWILIO_ACCOUNT_SID")
            from_num = _read_setting("TWILIO_FROM_NUMBER")
            if not sid or not from_num:
                return False, "Twilio requires TWILIO_ACCOUNT_SID and TWILIO_FROM_NUMBER in Secrets/.env."
            resp = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                auth=(sid, api_key),
                data={"From": from_num, "To": f"+91{digits}", "Body": message[:160]},
                timeout=10,
            )
            if resp.status_code in (200, 201):
                log_audit("SMS_REMINDER_SENT", user_id=user_id, entity_type="sms", entity_id=digits, details={"provider": "twilio"}, db_path=db_path)
                return True, f"SMS reminder sent to +91-{digits} via Twilio."
            return False, f"Twilio error (HTTP {resp.status_code}): {resp.text[:120]}"

        return False, f"Unsupported SMS_PROVIDER '{provider}'. Supported values: 'fast2sms', 'twilio'."
    except Exception as exc:
        log_audit("SMS_REMINDER_FAILED", user_id=user_id, entity_type="sms", entity_id=digits, details=str(exc), db_path=db_path)
        return False, f"SMS delivery failed ({type(exc).__name__}): {exc}"

"""Normalized SQLite database layer with versioned migrations for AshaCare AI."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "ashacare.db"

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version INTEGER PRIMARY KEY,
        description TEXT NOT NULL,
        applied_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS locations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        country TEXT NOT NULL DEFAULT 'India',
        state TEXT NOT NULL,
        district TEXT NOT NULL,
        city_town TEXT DEFAULT '',
        taluk_block TEXT DEFAULT '',
        village_locality TEXT DEFAULT '',
        pin_code TEXT DEFAULT '',
        latitude REAL,
        longitude REAL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        email TEXT UNIQUE,
        mobile TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('asha_worker', 'doctor', 'admin')),
        asha_worker_id TEXT UNIQUE,
        assigned_phc TEXT DEFAULT '',
        location_id INTEGER REFERENCES locations(id) ON DELETE SET NULL,
        is_verified INTEGER NOT NULL DEFAULT 0,
        is_active INTEGER NOT NULL DEFAULT 1,
        is_demo INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS asha_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        asha_worker_id TEXT UNIQUE NOT NULL,
        assigned_phc TEXT DEFAULT '',
        state TEXT NOT NULL DEFAULT '',
        district TEXT NOT NULL DEFAULT '',
        city_town TEXT DEFAULT '',
        taluk_block TEXT DEFAULT '',
        village_locality TEXT DEFAULT '',
        pin_code TEXT DEFAULT '',
        latitude REAL,
        longitude REAL,
        preferred_language TEXT NOT NULL DEFAULT 'English',
        assigned_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS family_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        family_code TEXT UNIQUE NOT NULL,
        head_of_family TEXT NOT NULL,
        village_locality TEXT DEFAULT '',
        taluk_block TEXT DEFAULT '',
        district TEXT DEFAULT '',
        state TEXT DEFAULT '',
        pin_code TEXT DEFAULT '',
        created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_uid TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        date_of_birth TEXT DEFAULT '',
        age INTEGER,
        gender TEXT NOT NULL CHECK(gender IN ('Female', 'Male', 'Other')),
        mobile TEXT DEFAULT '',
        address TEXT DEFAULT '',
        state TEXT DEFAULT '',
        district TEXT DEFAULT '',
        taluk_block TEXT DEFAULT '',
        city_village TEXT DEFAULT '',
        pin_code TEXT DEFAULT '',
        family_id INTEGER REFERENCES family_records(id) ON DELETE SET NULL,
        family_code TEXT DEFAULT '',
        emergency_contact TEXT DEFAULT '',
        blood_group TEXT DEFAULT '',
        medical_history TEXT DEFAULT '',
        allergies TEXT DEFAULT '',
        existing_conditions TEXT DEFAULT '',
        consent_recorded INTEGER NOT NULL DEFAULT 1,
        assigned_asha_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        latitude REAL,
        longitude REAL,
        sync_status TEXT NOT NULL DEFAULT 'synced',
        registration_date TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS pregnancy_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mother_uid TEXT UNIQUE NOT NULL,
        patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        lmp_date TEXT NOT NULL,
        edd_date TEXT NOT NULL,
        pregnancy_reg_date TEXT NOT NULL,
        relevant_history TEXT DEFAULT '',
        assigned_asha_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        assigned_phc TEXT DEFAULT '',
        warning_indicators TEXT DEFAULT '',
        review_status TEXT NOT NULL DEFAULT 'Routine',
        delivery_date TEXT DEFAULT '',
        delivery_outcome TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS antenatal_visits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pregnancy_id INTEGER NOT NULL REFERENCES pregnancy_records(id) ON DELETE CASCADE,
        visit_date TEXT NOT NULL,
        gestational_week INTEGER,
        blood_pressure TEXT DEFAULT '',
        hemoglobin REAL,
        weight_kg REAL,
        observations TEXT DEFAULT '',
        warning_flags TEXT DEFAULT '',
        recorded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS newborn_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        newborn_uid TEXT UNIQUE NOT NULL,
        mother_patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        pregnancy_id INTEGER REFERENCES pregnancy_records(id) ON DELETE SET NULL,
        child_name TEXT NOT NULL,
        birth_date TEXT NOT NULL,
        birth_weight_kg REAL,
        gender TEXT DEFAULT 'Female',
        delivery_place TEXT DEFAULT '',
        apgar_notes TEXT DEFAULT '',
        assigned_asha_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS child_health_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        newborn_id INTEGER REFERENCES newborn_records(id) ON DELETE CASCADE,
        patient_id INTEGER REFERENCES patients(id) ON DELETE CASCADE,
        measurement_date TEXT NOT NULL,
        height_cm REAL,
        weight_kg REAL,
        milestone_notes TEXT DEFAULT '',
        postnatal_notes TEXT DEFAULT '',
        recorded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS vaccinations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        newborn_id INTEGER REFERENCES newborn_records(id) ON DELETE CASCADE,
        patient_id INTEGER REFERENCES patients(id) ON DELETE CASCADE,
        vaccine_name TEXT NOT NULL,
        dose_label TEXT DEFAULT '',
        due_date TEXT NOT NULL,
        completed_date TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ('Scheduled', 'Completed', 'Missed', 'Rescheduled')),
        confirmed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS follow_up_schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        assigned_asha_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        category TEXT NOT NULL CHECK(category IN ('Antenatal', 'Postnatal', 'Newborn', 'Vaccination', 'General')),
        due_date TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Completed', 'Overdue', 'Rescheduled')),
        priority TEXT NOT NULL DEFAULT 'Normal',
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS home_visits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        follow_up_id INTEGER REFERENCES follow_up_schedules(id) ON DELETE SET NULL,
        patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        asha_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        visit_date TEXT NOT NULL,
        visit_type TEXT NOT NULL,
        observations TEXT DEFAULT '',
        follow_up_notes TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS healthcare_facilities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        osm_id TEXT,
        name TEXT NOT NULL,
        facility_type TEXT NOT NULL,
        ownership TEXT DEFAULT '',
        address TEXT DEFAULT '',
        state TEXT DEFAULT '',
        district TEXT DEFAULT '',
        city_locality TEXT DEFAULT '',
        latitude REAL,
        longitude REAL,
        phone TEXT DEFAULT '',
        website TEXT DEFAULT '',
        data_source TEXT NOT NULL DEFAULT 'OpenStreetMap / Overpass API',
        verified INTEGER NOT NULL DEFAULT 0,
        cached_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS referrals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        pregnancy_id INTEGER REFERENCES pregnancy_records(id) ON DELETE SET NULL,
        referred_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        target_facility TEXT NOT NULL,
        reason TEXT NOT NULL,
        urgency TEXT NOT NULL DEFAULT 'Standard',
        status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open', 'Under Review', 'Completed', 'Closed')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS consultations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        pregnancy_id INTEGER REFERENCES pregnancy_records(id) ON DELETE SET NULL,
        doctor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        consultation_date TEXT NOT NULL,
        observations TEXT NOT NULL,
        recommendations TEXT DEFAULT '',
        review_status TEXT NOT NULL DEFAULT 'Reviewed',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        category TEXT DEFAULT 'info',
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS medical_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
        uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        file_name TEXT NOT NULL,
        stored_path TEXT NOT NULL,
        mime_type TEXT DEFAULT '',
        notes TEXT DEFAULT '',
        uploaded_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        action TEXT NOT NULL,
        entity_type TEXT DEFAULT '',
        entity_id TEXT DEFAULT '',
        details TEXT DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sync_queue (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_record_uuid TEXT UNIQUE NOT NULL,
        entity_type TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'synced', 'failed')),
        created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at TEXT NOT NULL,
        synced_at TEXT DEFAULT ''
    )
    """,
]

INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_users_mobile ON users(mobile)",
    "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)",
    "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)",
    "CREATE INDEX IF NOT EXISTS idx_patients_uid ON patients(patient_uid)",
    "CREATE INDEX IF NOT EXISTS idx_patients_asha ON patients(assigned_asha_id)",
    "CREATE INDEX IF NOT EXISTS idx_patients_location ON patients(state, district, city_village)",
    "CREATE INDEX IF NOT EXISTS idx_pregnancy_patient ON pregnancy_records(patient_id)",
    "CREATE INDEX IF NOT EXISTS idx_followup_due ON follow_up_schedules(due_date, status)",
    "CREATE INDEX IF NOT EXISTS idx_vaccinations_due ON vaccinations(due_date, status)",
    "CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at)",
]


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db_path(db_path: str | Path | None = None) -> Path:
    """Resolve the active SQLite database path."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("ASHACARE_DB_PATH")
    if env_path:
        path = Path(env_path)
        if not path.is_absolute():
            path = Path(__file__).resolve().parent.parent / path
        return path
    return DEFAULT_DB_PATH


@contextmanager
def get_connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with foreign keys enabled."""
    target = get_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None) -> Path:
    """Initialize all database tables, indexes, and initial migration marker."""
    target = get_db_path(db_path)
    with get_connection(target) as conn:
        for stmt in SCHEMA_STATEMENTS:
            conn.execute(stmt)
        for idx in INDEX_STATEMENTS:
            conn.execute(idx)
        existing = conn.execute(
            "SELECT version FROM schema_migrations WHERE version = 1"
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                (1, "Initial normalized AshaCare AI schema", utc_now()),
            )
        # Safe non-destructive Migration v2: preferred_language on users table
        v2 = conn.execute(
            "SELECT version FROM schema_migrations WHERE version = 2"
        ).fetchone()
        if not v2:
            user_cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
            }
            if "preferred_language" not in user_cols:
                conn.execute(
                    "ALTER TABLE users ADD COLUMN preferred_language TEXT NOT NULL DEFAULT 'English'"
                )
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                (2, "Add preferred_language column to users for multilingual persistence", utc_now()),
            )
    return target


def log_audit(
    action: str,
    user_id: int | None = None,
    entity_type: str = "",
    entity_id: str = "",
    details: dict[str, Any] | str = "",
    db_path: str | Path | None = None,
) -> None:
    """Write an entry to the audit_logs table."""
    detail_str = json.dumps(details, ensure_ascii=False) if isinstance(details, dict) else str(details)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, action, entity_type, str(entity_id), detail_str, utc_now()),
        )

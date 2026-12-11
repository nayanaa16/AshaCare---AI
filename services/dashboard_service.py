"""Database-backed dashboard metrics, notifications, and location profile updates."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from database.db import get_connection, log_audit, utc_now


def get_dashboard_metrics(
    user: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Return live SQLite counts and lists scoped to the logged-in user's role."""
    role = user.get("role", "asha_worker")
    user_id = int(user["id"])
    today_str = date.today().isoformat()

    with get_connection(db_path) as conn:
        if role == "asha_worker":
            patient_filter = "WHERE assigned_asha_id = ?"
            patient_params: tuple[Any, ...] = (user_id,)
            followup_filter = "WHERE assigned_asha_id = ?"
            followup_params: tuple[Any, ...] = (user_id,)
            visit_filter = "WHERE asha_id = ?"
            visit_params: tuple[Any, ...] = (user_id,)
        else:
            patient_filter = ""
            patient_params = ()
            followup_filter = ""
            followup_params = ()
            visit_filter = ""
            visit_params = ()

        total_patients = conn.execute(
            f"SELECT COUNT(*) AS c FROM patients {patient_filter}",
            patient_params,
        ).fetchone()["c"]

        pregnant_women = conn.execute(
            f"SELECT COUNT(*) AS c FROM pregnancy_records {patient_filter} {'AND' if patient_filter else 'WHERE'} delivery_date = ''",
            patient_params,
        ).fetchone()["c"]

        newborns_count = conn.execute(
            f"SELECT COUNT(*) AS c FROM newborn_records {patient_filter}",
            patient_params,
        ).fetchone()["c"]

        children_count = conn.execute(
            f"SELECT COUNT(*) AS c FROM patients {patient_filter} {'AND' if patient_filter else 'WHERE'} age <= 5",
            patient_params,
        ).fetchone()["c"]

        pending_followups = conn.execute(
            f"SELECT COUNT(*) AS c FROM follow_up_schedules {followup_filter} {'AND' if followup_filter else 'WHERE'} status IN ('Pending', 'Overdue', 'Rescheduled')",
            followup_params,
        ).fetchone()["c"]

        overdue_visits = conn.execute(
            f"SELECT COUNT(*) AS c FROM follow_up_schedules {followup_filter} {'AND' if followup_filter else 'WHERE'} (status = 'Overdue' OR (status IN ('Pending', 'Rescheduled') AND due_date < ?))",
            (*followup_params, today_str),
        ).fetchone()["c"]

        completed_visits = conn.execute(
            f"SELECT COUNT(*) AS c FROM home_visits {visit_filter}",
            visit_params,
        ).fetchone()["c"]

        upcoming_vaccinations = conn.execute(
            "SELECT COUNT(*) AS c FROM vaccinations WHERE status IN ('Scheduled', 'Missed')"
        ).fetchone()["c"]

        review_required = conn.execute(
            "SELECT COUNT(*) AS c FROM pregnancy_records WHERE review_status = 'Needs Medical Review'"
        ).fetchone()["c"]

        open_referrals = conn.execute(
            "SELECT COUNT(*) AS c FROM referrals WHERE status IN ('Open', 'Under Review')"
        ).fetchone()["c"]

        notifications = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM notifications
                WHERE user_id = ? OR user_id IS NULL
                ORDER BY is_read ASC, id DESC
                LIMIT 10
                """,
                (user_id,),
            ).fetchall()
        ]

        recent_visits = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT hv.*, p.full_name AS patient_name, p.city_village
                FROM home_visits hv
                JOIN patients p ON hv.patient_id = p.id
                {('WHERE hv.asha_id = ?' if role == 'asha_worker' else '')}
                ORDER BY hv.visit_date DESC, hv.id DESC
                LIMIT 6
                """,
                visit_params,
            ).fetchall()
        ]

        upcoming_followups = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT fs.*, p.full_name AS patient_name, p.city_village
                FROM follow_up_schedules fs
                JOIN patients p ON fs.patient_id = p.id
                {('WHERE fs.assigned_asha_id = ?' if role == 'asha_worker' else '')}
                ORDER BY CASE WHEN fs.status = 'Overdue' THEN 0 WHEN fs.status = 'Pending' THEN 1 ELSE 2 END,
                         fs.due_date ASC
                LIMIT 8
                """,
                followup_params,
            ).fetchall()
        ]

        extra_admin = {}
        if role == "admin":
            extra_admin = {
                "total_users": conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"],
                "asha_count": conn.execute("SELECT COUNT(*) AS c FROM users WHERE role = 'asha_worker'").fetchone()["c"],
                "pending_verifications": conn.execute("SELECT COUNT(*) AS c FROM users WHERE is_verified = 0").fetchone()["c"],
                "audit_count": conn.execute("SELECT COUNT(*) AS c FROM audit_logs").fetchone()["c"],
            }

    return {
        "total_patients": total_patients,
        "pregnant_women": pregnant_women,
        "newborns_count": newborns_count,
        "children_count": children_count,
        "pending_followups": pending_followups,
        "overdue_visits": overdue_visits,
        "completed_visits": completed_visits,
        "upcoming_vaccinations": upcoming_vaccinations,
        "review_required": review_required,
        "open_referrals": open_referrals,
        "notifications": notifications,
        "recent_visits": recent_visits,
        "upcoming_followups": upcoming_followups,
        "extra_admin": extra_admin,
    }


def mark_notification_read(notification_id: int, db_path: str | Path | None = None) -> None:
    """Mark a single notification as read."""
    with get_connection(db_path) as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notification_id,))


def update_user_working_location(
    user_id: int,
    state: str,
    district: str,
    city_town: str,
    taluk_block: str,
    village_locality: str,
    pin_code: str,
    assigned_phc: str,
    latitude: float | None = None,
    longitude: float | None = None,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Update a user's saved working location in locations, users, and asha_profiles."""
    if not state.strip() or not district.strip():
        return False, "State and District are required."
    now = utc_now()
    with get_connection(db_path) as conn:
        user_row = conn.execute("SELECT location_id, role FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user_row:
            return False, "User record not found."
        loc_id = user_row["location_id"]
        if loc_id:
            conn.execute(
                """
                UPDATE locations
                SET state = ?, district = ?, city_town = ?, taluk_block = ?,
                    village_locality = ?, pin_code = ?, latitude = ?, longitude = ?
                WHERE id = ?
                """,
                (
                    state.strip(),
                    district.strip(),
                    city_town.strip(),
                    taluk_block.strip(),
                    village_locality.strip(),
                    pin_code.strip(),
                    latitude,
                    longitude,
                    loc_id,
                ),
            )
        else:
            cur = conn.execute(
                """
                INSERT INTO locations (
                    country, state, district, city_town, taluk_block,
                    village_locality, pin_code, latitude, longitude, created_at
                )
                VALUES ('India', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    state.strip(),
                    district.strip(),
                    city_town.strip(),
                    taluk_block.strip(),
                    village_locality.strip(),
                    pin_code.strip(),
                    latitude,
                    longitude,
                    now,
                ),
            )
            loc_id = cur.lastrowid
            conn.execute("UPDATE users SET location_id = ? WHERE id = ?", (loc_id, user_id))

        conn.execute(
            "UPDATE users SET assigned_phc = ?, updated_at = ? WHERE id = ?",
            (assigned_phc.strip(), now, user_id),
        )
        if user_row["role"] == "asha_worker":
            conn.execute(
                """
                UPDATE asha_profiles
                SET assigned_phc = ?, state = ?, district = ?, city_town = ?,
                    taluk_block = ?, village_locality = ?, pin_code = ?,
                    latitude = ?, longitude = ?, updated_at = ?
                WHERE user_id = ?
                """,
                (
                    assigned_phc.strip(),
                    state.strip(),
                    district.strip(),
                    city_town.strip(),
                    taluk_block.strip(),
                    village_locality.strip(),
                    pin_code.strip(),
                    latitude,
                    longitude,
                    now,
                    user_id,
                ),
            )
    log_audit(
        action="USER_LOCATION_UPDATED",
        user_id=user_id,
        entity_type="locations",
        entity_id=str(loc_id),
        details={"state": state, "district": district, "village": village_locality},
        db_path=db_path,
    )
    return True, "Working location saved to database."

"""Idempotent synthetic hackathon demo data seeder for AshaCare AI."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from authentication.auth import seed_demo_accounts
from database.db import get_connection, init_db, utc_now


def seed_demo_healthcare_data(db_path: str | Path | None = None) -> None:
    """Populate synthetic patients, maternal, newborn, vaccination, and follow-up records if empty."""
    init_db(db_path)
    seed_demo_accounts(db_path)

    with get_connection(db_path) as conn:
        existing_patients = conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
        if existing_patients > 0:
            return

        asha_row = conn.execute(
            "SELECT id FROM users WHERE email = 'asha@ashacare.in'"
        ).fetchone()
        doc_row = conn.execute(
            "SELECT id FROM users WHERE email = 'doctor@ashacare.in'"
        ).fetchone()
        asha_id = asha_row["id"] if asha_row else None
        doc_id = doc_row["id"] if doc_row else None

        today = date.today()
        now = utc_now()

        # Family records
        families = [
            ("FAM-MYS-001", "Ramesh Gowda", "Hullahalli", "Nanjangud", "Mysuru", "Karnataka", "571314"),
            ("FAM-MYS-002", "Mahesh Naik", "Hullahalli", "Nanjangud", "Mysuru", "Karnataka", "571314"),
            ("FAM-MYS-003", "Siddaraju", "Debur", "Nanjangud", "Mysuru", "Karnataka", "571301"),
        ]
        fam_ids: list[int] = []
        for code, head, vil, tal, dist, st, pin in families:
            cur = conn.execute(
                """
                INSERT INTO family_records (
                    family_code, head_of_family, village_locality, taluk_block,
                    district, state, pin_code, created_by, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (code, head, vil, tal, dist, st, pin, asha_id, now),
            )
            fam_ids.append(cur.lastrowid)

        # Synthetic patients
        patients = [
            (
                "PAT-2026-0001", "Lakshmi Ramesh", "1999-05-14", 27, "Female", "9845090001",
                "Ward 2, Temple Street, Hullahalli", "Karnataka", "Mysuru", "Nanjangud", "Hullahalli", "571314",
                fam_ids[0], "FAM-MYS-001", "9845090002", "O+", "First pregnancy, mild anemia noted in 2nd trimester",
                "None known", "Mild Anemia (Hb 10.2 g/dL)", 1, asha_id, 12.1012, 76.5579, "synced",
                (today - timedelta(days=45)).isoformat(),
            ),
            (
                "PAT-2026-0002", "Savitha Mahesh", "1996-11-22", 30, "Female", "9845090003",
                "Main Road, Hullahalli", "Karnataka", "Mysuru", "Nanjangud", "Hullahalli", "571314",
                fam_ids[1], "FAM-MYS-002", "9845090004", "B+", "Second pregnancy, previous normal delivery",
                "Penicillin", "Gestational hypertension monitoring", 1, asha_id, 12.1045, 76.5601, "synced",
                (today - timedelta(days=32)).isoformat(),
            ),
            (
                "PAT-2026-0003", "Ananya Siddaraju", "2001-03-08", 25, "Female", "9845090005",
                "Colony Cross, Debur", "Karnataka", "Mysuru", "Nanjangud", "Debur", "571301",
                fam_ids[2], "FAM-MYS-003", "9845090006", "A+", "Postnatal mother (delivered 28 days ago)",
                "None known", "None", 1, asha_id, 12.1230, 76.6450, "synced",
                (today - timedelta(days=75)).isoformat(),
            ),
            (
                "PAT-2026-0004", "Baby Aarav Siddaraju", (today - timedelta(days=28)).isoformat(), 0, "Male", "9845090005",
                "Colony Cross, Debur", "Karnataka", "Mysuru", "Nanjangud", "Debur", "571301",
                fam_ids[2], "FAM-MYS-003", "9845090006", "A+", "Full-term institutional birth at Nanjangud CHC",
                "None", "Healthy newborn", 1, asha_id, 12.1230, 76.6450, "synced",
                (today - timedelta(days=26)).isoformat(),
            ),
            (
                "PAT-2026-0005", "Divya Kumar (Child)", (today - timedelta(days=410)).isoformat(), 1, "Female", "9845090007",
                "Near Anganwadi, Hullahalli", "Karnataka", "Mysuru", "Nanjangud", "Hullahalli", "571314",
                fam_ids[0], "FAM-MYS-001", "9845090001", "O+", "Growth & immunization tracking",
                "None", "None", 1, asha_id, 12.0998, 76.5554, "synced",
                (today - timedelta(days=90)).isoformat(),
            ),
        ]

        patient_ids: list[int] = []
        for p in patients:
            cur = conn.execute(
                """
                INSERT INTO patients (
                    patient_uid, full_name, date_of_birth, age, gender, mobile,
                    address, state, district, taluk_block, city_village, pin_code,
                    family_id, family_code, emergency_contact, blood_group,
                    medical_history, allergies, existing_conditions, consent_recorded,
                    assigned_asha_id, latitude, longitude, sync_status,
                    registration_date, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*p, now),
            )
            patient_ids.append(cur.lastrowid)

        # Pregnancy records
        lmp1 = today - timedelta(weeks=26)
        edd1 = lmp1 + timedelta(days=280)
        cur_p1 = conn.execute(
            """
            INSERT INTO pregnancy_records (
                mother_uid, patient_id, lmp_date, edd_date, pregnancy_reg_date,
                relevant_history, assigned_asha_id, assigned_phc,
                warning_indicators, review_status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "MTH-2026-0001", patient_ids[0], lmp1.isoformat(), edd1.isoformat(),
                (today - timedelta(days=40)).isoformat(),
                "Primigravida, receiving IFA & calcium supplementation",
                asha_id, "Hullahalli Primary Health Centre", "", "Routine", now, now,
            ),
        )
        preg1_id = cur_p1.lastrowid

        lmp2 = today - timedelta(weeks=32)
        edd2 = lmp2 + timedelta(days=280)
        cur_p2 = conn.execute(
            """
            INSERT INTO pregnancy_records (
                mother_uid, patient_id, lmp_date, edd_date, pregnancy_reg_date,
                relevant_history, assigned_asha_id, assigned_phc,
                warning_indicators, review_status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "MTH-2026-0002", patient_ids[1], lmp2.isoformat(), edd2.isoformat(),
                (today - timedelta(days=30)).isoformat(),
                "Elevated BP noted at last check-up; referred for Medical Officer review",
                asha_id, "Hullahalli Primary Health Centre",
                "Elevated BP (142/92 mmHg) - Medical review advised", "Needs Medical Review", now, now,
            ),
        )
        preg2_id = cur_p2.lastrowid

        # Antenatal visits
        conn.execute(
            """
            INSERT INTO antenatal_visits (
                pregnancy_id, visit_date, gestational_week, blood_pressure,
                hemoglobin, weight_kg, observations, warning_flags, recorded_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (preg1_id, (today - timedelta(days=14)).isoformat(), 24, "116/74", 10.2, 56.5, "Fetal movements normal; IFA tablets provided.", "", asha_id, now),
        )
        conn.execute(
            """
            INSERT INTO antenatal_visits (
                pregnancy_id, visit_date, gestational_week, blood_pressure,
                hemoglobin, weight_kg, observations, warning_flags, recorded_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (preg2_id, (today - timedelta(days=6)).isoformat(), 31, "142/92", 11.1, 63.0, "Mild ankle swelling and elevated BP reading.", "Elevated BP >= 140/90", asha_id, now),
        )

        # Newborn record linked to mother patient_ids[2]
        cur_nb = conn.execute(
            """
            INSERT INTO newborn_records (
                newborn_uid, mother_patient_id, child_name, birth_date,
                birth_weight_kg, gender, delivery_place, apgar_notes,
                assigned_asha_id, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "NB-2026-0001", patient_ids[2], "Baby Aarav Siddaraju",
                (today - timedelta(days=28)).isoformat(), 2.95, "Male",
                "Nanjangud Sub-District Hospital", "Active cry at birth; exclusive breastfeeding started",
                asha_id, now,
            ),
        )
        nb_id = cur_nb.lastrowid

        conn.execute(
            """
            INSERT INTO child_health_records (
                newborn_id, patient_id, measurement_date, height_cm, weight_kg,
                milestone_notes, postnatal_notes, recorded_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (nb_id, patient_ids[3], (today - timedelta(days=7)).isoformat(), 52.0, 3.45, "Good sucking reflex, alerts to sound", "Cord stump clean and dry", asha_id, now),
        )

        # Vaccinations
        vacs = [
            (nb_id, patient_ids[3], "BCG", "At Birth", (today - timedelta(days=27)).isoformat(), (today - timedelta(days=27)).isoformat(), "Completed", doc_id, "Given at delivery facility"),
            (nb_id, patient_ids[3], "OPV-0", "At Birth", (today - timedelta(days=27)).isoformat(), (today - timedelta(days=27)).isoformat(), "Completed", doc_id, "Zero dose oral polio"),
            (nb_id, patient_ids[3], "Pentavalent-1 & OPV-1", "6 Weeks", (today + timedelta(days=14)).isoformat(), "", "Scheduled", None, "Upcoming 6-week immunization"),
            (None, patient_ids[4], "MR-1 (Measles-Rubella)", "9 Months", (today - timedelta(days=15)).isoformat(), "", "Missed", None, "Missed appointment; reschedule immediately"),
        ]
        for v in vacs:
            conn.execute(
                """
                INSERT INTO vaccinations (
                    newborn_id, patient_id, vaccine_name, dose_label, due_date,
                    completed_date, status, confirmed_by, notes, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*v, now),
            )

        # Follow-up schedules (Pending, Overdue, Completed)
        followups = [
            (patient_ids[0], asha_id, "Antenatal", today.isoformat(), "Pending", "Normal", "Routine 26-week ANC BP & hemoglobin follow-up"),
            (patient_ids[1], asha_id, "Antenatal", (today - timedelta(days=2)).isoformat(), "Overdue", "High", "Follow up on elevated BP referral to Hullahalli PHC"),
            (patient_ids[3], asha_id, "Newborn", (today + timedelta(days=2)).isoformat(), "Pending", "Normal", "HBNC Day-28 newborn weight and feeding check"),
            (patient_ids[4], asha_id, "Vaccination", (today - timedelta(days=5)).isoformat(), "Overdue", "High", "Reschedule missed MR-1 vaccination"),
            (patient_ids[2], asha_id, "Postnatal", (today - timedelta(days=10)).isoformat(), "Completed", "Normal", "PNC Day-14 visit completed; mother recovering well"),
        ]
        for pid, aid, cat, due, st, prio, notes in followups:
            conn.execute(
                """
                INSERT INTO follow_up_schedules (
                    patient_id, assigned_asha_id, category, due_date, status,
                    priority, notes, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (pid, aid, cat, due, st, prio, notes, now, now),
            )

        # Completed home visits
        conn.execute(
            """
            INSERT INTO home_visits (
                patient_id, asha_id, visit_date, visit_type, observations, follow_up_notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (patient_ids[2], asha_id, (today - timedelta(days=10)).isoformat(), "Postnatal Check-up", "Mother BP normal, lochia normal, breastfeeding well.", "Next check at 6 weeks", now),
        )
        conn.execute(
            """
            INSERT INTO home_visits (
                patient_id, asha_id, visit_date, visit_type, observations, follow_up_notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (patient_ids[0], asha_id, (today - timedelta(days=14)).isoformat(), "Antenatal Visit", "Supplements verified, nutrition counseling given.", "Check Hb next visit", now),
        )

        # Referral for Savitha Mahesh
        conn.execute(
            """
            INSERT INTO referrals (
                patient_id, pregnancy_id, referred_by, target_facility,
                reason, urgency, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_ids[1], preg2_id, asha_id, "Hullahalli Primary Health Centre",
                "BP 142/92 mmHg recorded at 31 weeks; Medical Officer evaluation requested.",
                "Urgent", "Open", now, now,
            ),
        )

        # Notifications
        if asha_id:
            notifs = [
                (asha_id, "Urgent Antenatal Referral Follow-up", "Savitha Mahesh has BP 142/92 mmHg noted during ANC visit; verify PHC Medical Officer review.", "warning"),
                (asha_id, "Missed Immunization Alert", "Divya Kumar (Child) has a missed MR-1 dose overdue by 15 days.", "alert"),
                (asha_id, "Today's ANC Check-up", "Lakshmi Ramesh is scheduled for a routine 26-week ANC home visit today.", "info"),
            ]
            for uid, title, msg, cat in notifs:
                conn.execute(
                    """
                    INSERT INTO notifications (user_id, title, message, category, is_read, created_at)
                    VALUES (?, ?, ?, ?, 0, ?)
                    """,
                    (uid, title, msg, cat, now),
                )

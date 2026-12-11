"""Secure authentication, password hashing, validation, and demo seeding."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path
from typing import Any

from database.db import get_connection, init_db, log_audit, utc_now

ROLES = {
    "asha_worker": "ASHA Worker",
    "doctor": "Doctor / Medical Officer",
    "admin": "Administrator",
}

ROLE_LABELS_TO_KEYS = {label: key for key, label in ROLES.items()}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
PIN_RE = re.compile(r"^\d{6}$")


def _get_session_secret() -> bytes:
    """Return signing secret for session tokens (derived safely, never hardcoded password)."""
    env_secret = os.getenv("ASHACARE_SECRET_KEY", "").strip()
    if env_secret and env_secret != "change-this-in-production":
        return env_secret.encode("utf-8")
    key_file = Path(__file__).resolve().parent.parent / "database" / ".session_secret"
    if key_file.exists():
        return key_file.read_bytes().strip()
    key_file.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32).encode("utf-8")
    key_file.write_bytes(generated)
    return generated


def create_session_token(user_id: int, role: str, ttl_seconds: int = 86400 * 7) -> str:
    """Create a signed HMAC session token for Remember-Me persistence."""
    payload = {"uid": int(user_id), "role": role, "exp": int(time.time()) + ttl_seconds}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = hmac.new(_get_session_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    """Verify a signed session token and return the active user dictionary if valid."""
    if not token or "." not in token:
        return None
    try:
        b64, sig = token.rsplit(".", 1)
        expected_sig = hmac.new(_get_session_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        user = get_user_by_id(int(payload["uid"]), db_path=db_path)
        if not user or not user.get("is_active"):
            return None
        if user.get("role") != payload.get("role"):
            return None
        return user
    except Exception:
        return None


def has_role(user: dict[str, Any] | None, allowed_roles: tuple[str, ...] | list[str]) -> bool:
    """Check whether the authenticated user holds one of the allowed roles."""
    return bool(user and user.get("role") in allowed_roles and user.get("is_active", 1))


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if not password:
        raise ValueError("Password cannot be empty.")
    salt_hex = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        120_000,
    ).hex()
    return f"pbkdf2_sha256${salt_hex}${derived}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        algo, salt_hex, expected = stored_hash.split("$", 2)
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    candidate = hash_password(password, salt_hex).split("$", 2)[2]
    return hmac.compare_digest(candidate, expected)


def normalize_mobile(mobile: str) -> str:
    """Strip spaces, dashes, and +91 prefix from an Indian mobile number."""
    digits = re.sub(r"\D", "", mobile or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def validate_registration_input(
    full_name: str,
    mobile: str,
    email: str,
    password: str,
    confirm_password: str,
    role: str,
    asha_worker_id: str,
    state: str,
    district: str,
    pin_code: str = "",
) -> list[str]:
    """Validate user registration inputs and return human-readable error messages."""
    errors: list[str] = []
    if len((full_name or "").strip()) < 2:
        errors.append("Full name must be at least 2 characters.")
    clean_mobile = normalize_mobile(mobile)
    if not MOBILE_RE.match(clean_mobile):
        errors.append("Enter a valid 10-digit Indian mobile number (starting with 6-9).")
    clean_email = (email or "").strip().lower()
    if clean_email and not EMAIL_RE.match(clean_email):
        errors.append("Enter a valid email address.")
    if role not in ROLES:
        errors.append("Select a valid role.")
    if role == "asha_worker" and len((asha_worker_id or "").strip()) < 3:
        errors.append("ASHA Worker ID is required for ASHA Worker accounts.")
    if len(password or "") < 6:
        errors.append("Password must be at least 6 characters long.")
    if password != confirm_password:
        errors.append("Password and Confirm Password do not match.")
    if not (state or "").strip():
        errors.append("State / Union Territory is required.")
    if not (district or "").strip():
        errors.append("District is required.")
    if (pin_code or "").strip() and not PIN_RE.match(pin_code.strip()):
        errors.append("PIN code must be 6 digits if provided.")
    return errors


def register_user(
    full_name: str,
    mobile: str,
    email: str,
    password: str,
    confirm_password: str,
    role: str,
    asha_worker_id: str = "",
    state: str = "",
    district: str = "",
    city_town: str = "",
    taluk_block: str = "",
    village_locality: str = "",
    pin_code: str = "",
    assigned_phc: str = "",
    preferred_language: str = "English",
    latitude: float | None = None,
    longitude: float | None = None,
    is_verified: int = 1,
    is_demo: int = 0,
    db_path: str | Path | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Register a new user with location, role profile, and duplicate checks."""
    init_db(db_path)
    errors = validate_registration_input(
        full_name=full_name,
        mobile=mobile,
        email=email,
        password=password,
        confirm_password=confirm_password,
        role=role,
        asha_worker_id=asha_worker_id,
        state=state,
        district=district,
        pin_code=pin_code,
    )
    if errors:
        return False, " ".join(errors), None

    clean_mobile = normalize_mobile(mobile)
    clean_email = (email or "").strip().lower() or None
    clean_asha_id = (asha_worker_id or "").strip().upper() or None
    now = utc_now()
    pwd_hash = hash_password(password)

    with get_connection(db_path) as conn:
        dup_mobile = conn.execute(
            "SELECT id FROM users WHERE mobile = ?", (clean_mobile,)
        ).fetchone()
        if dup_mobile:
            return False, "An account with this mobile number already exists.", None

        if clean_email:
            dup_email = conn.execute(
                "SELECT id FROM users WHERE lower(email) = ?", (clean_email,)
            ).fetchone()
            if dup_email:
                return False, "An account with this email address already exists.", None

        if clean_asha_id:
            dup_asha = conn.execute(
                "SELECT id FROM users WHERE upper(asha_worker_id) = ?", (clean_asha_id,)
            ).fetchone()
            if dup_asha:
                return False, "This ASHA / Staff ID is already registered.", None

        cur_loc = conn.execute(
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
        location_id = cur_loc.lastrowid

        cur_user = conn.execute(
            """
            INSERT INTO users (
                full_name, email, mobile, password_hash, role, asha_worker_id,
                assigned_phc, location_id, preferred_language, is_verified, is_active, is_demo,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (
                full_name.strip(),
                clean_email,
                clean_mobile,
                pwd_hash,
                role,
                clean_asha_id,
                assigned_phc.strip(),
                location_id,
                (preferred_language or "English").strip(),
                is_verified,
                is_demo,
                now,
                now,
            ),
        )
        user_id = cur_user.lastrowid

        if role == "asha_worker":
            conn.execute(
                """
                INSERT INTO asha_profiles (
                    user_id, asha_worker_id, assigned_phc, state, district,
                    city_town, taluk_block, village_locality, pin_code,
                    latitude, longitude, preferred_language, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    clean_asha_id,
                    assigned_phc.strip(),
                    state.strip(),
                    district.strip(),
                    city_town.strip(),
                    taluk_block.strip(),
                    village_locality.strip(),
                    pin_code.strip(),
                    latitude,
                    longitude,
                    (preferred_language or "English").strip(),
                    now,
                ),
            )

    log_audit(
        action="USER_REGISTERED",
        user_id=user_id,
        entity_type="users",
        entity_id=str(user_id),
        details={"role": role, "state": state, "district": district},
        db_path=db_path,
    )
    user = get_user_by_id(user_id, db_path=db_path)
    return True, "Account created successfully! Welcome to AshaCare AI.", user


def authenticate_user(
    identifier: str,
    password: str,
    db_path: str | Path | None = None,
) -> tuple[bool, str, dict[str, Any] | None]:
    """Authenticate a user by mobile number, email address, or ASHA/Staff ID."""
    init_db(db_path)
    ident = (identifier or "").strip()
    if not ident or not password:
        return False, "Please enter your mobile number/email/ID and password.", None

    clean_mobile = normalize_mobile(ident)
    clean_email = ident.lower()
    clean_id = ident.upper()

    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.*, l.country, l.state, l.district, l.city_town,
                   l.taluk_block, l.village_locality, l.pin_code,
                   l.latitude, l.longitude
            FROM users u
            LEFT JOIN locations l ON u.location_id = l.id
            WHERE u.mobile = ? OR lower(u.email) = ? OR upper(u.asha_worker_id) = ?
            """,
            (clean_mobile, clean_email, clean_id),
        ).fetchone()

    if not row:
        return False, "No account found for that mobile number, email, or Staff ID.", None
    if not row["is_active"]:
        return False, "This account is deactivated. Please contact an Administrator.", None
    if not verify_password(password, row["password_hash"]):
        return False, "Incorrect password. Please try again.", None

    user_dict = dict(row)
    user_dict.pop("password_hash", None)
    log_audit(
        action="USER_LOGIN",
        user_id=user_dict["id"],
        entity_type="users",
        entity_id=str(user_dict["id"]),
        details={"role": user_dict["role"]},
        db_path=db_path,
    )
    return True, "Signed in successfully.", user_dict


def get_user_by_id(user_id: int, db_path: str | Path | None = None) -> dict[str, Any] | None:
    """Fetch user details joined with their location."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.*, l.country, l.state, l.district, l.city_town,
                   l.taluk_block, l.village_locality, l.pin_code,
                   l.latitude, l.longitude
            FROM users u
            LEFT JOIN locations l ON u.location_id = l.id
            WHERE u.id = ?
            """,
            (user_id,),
        ).fetchone()
    if not row:
        return None
    data = dict(row)
    data.pop("password_hash", None)
    return data


def update_user_language(
    user_id: int,
    language: str,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Persist the user's preferred language in users and asha_profiles."""
    allowed = ("English", "Kannada", "Urdu", "Telugu", "Tamil")
    lang = (language or "English").strip()
    if lang not in allowed:
        return False, "Unsupported language selection."
    now = utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE users SET preferred_language = ?, updated_at = ? WHERE id = ?",
            (lang, now, user_id),
        )
        conn.execute(
            "UPDATE asha_profiles SET preferred_language = ?, updated_at = ? WHERE user_id = ?",
            (lang, now, user_id),
        )
    log_audit(
        action="USER_LANGUAGE_UPDATED",
        user_id=user_id,
        entity_type="users",
        entity_id=str(user_id),
        details={"preferred_language": lang},
        db_path=db_path,
    )
    return True, f"Preferred language updated to {lang}."


def reset_password(
    identifier: str,
    new_password: str,
    confirm_password: str,
    db_path: str | Path | None = None,
) -> tuple[bool, str]:
    """Reset password for an existing account (for hackathon / self-service flow)."""
    if len(new_password or "") < 6:
        return False, "New password must be at least 6 characters."
    if new_password != confirm_password:
        return False, "Passwords do not match."
    ident = (identifier or "").strip()
    clean_mobile = normalize_mobile(ident)
    clean_email = ident.lower()
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id FROM users WHERE mobile = ? OR lower(email) = ?",
            (clean_mobile, clean_email),
        ).fetchone()
        if not row:
            return False, "No account found matching that mobile number or email."
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (hash_password(new_password), utc_now(), row["id"]),
        )
    log_audit(
        action="PASSWORD_RESET",
        user_id=row["id"],
        entity_type="users",
        entity_id=str(row["id"]),
        db_path=db_path,
    )
    return True, "Password updated successfully. You can now sign in."


def seed_demo_accounts(db_path: str | Path | None = None) -> None:
    """Create synthetic hackathon demo accounts if they do not exist."""
    init_db(db_path)
    demo_users = [
        {
            "full_name": "Kavitha Gowda (Demo ASHA)",
            "mobile": "9845011111",
            "email": "asha@ashacare.in",
            "password": "DemoUser@2026",
            "role": "asha_worker",
            "asha_worker_id": "ASHA-KA-MYS-101",
            "state": "Karnataka",
            "district": "Mysuru",
            "city_town": "Nanjangud",
            "taluk_block": "Nanjangud",
            "village_locality": "Hullahalli",
            "pin_code": "571314",
            "assigned_phc": "Hullahalli Primary Health Centre",
            "latitude": 12.1008,
            "longitude": 76.5572,
        },
        {
            "full_name": "Dr. Aravind Rao (Demo MO)",
            "mobile": "9845022222",
            "email": "doctor@ashacare.in",
            "password": "DemoUser@2026",
            "role": "doctor",
            "asha_worker_id": "MO-KA-MYS-04",
            "state": "Karnataka",
            "district": "Mysuru",
            "city_town": "Mysuru",
            "taluk_block": "Mysuru",
            "village_locality": "Vijayanagar",
            "pin_code": "570017",
            "assigned_phc": "Mysuru District Hospital & CHC",
            "latitude": 12.3176,
            "longitude": 76.6186,
        },
        {
            "full_name": "Meenakshi Iyer (Demo Admin)",
            "mobile": "9845033333",
            "email": "admin@ashacare.in",
            "password": "DemoUser@2026",
            "role": "admin",
            "asha_worker_id": "ADM-KA-BLR-01",
            "state": "Karnataka",
            "district": "Bengaluru Urban",
            "city_town": "Bengaluru",
            "taluk_block": "Bengaluru North",
            "village_locality": "Yelahanka",
            "pin_code": "560064",
            "assigned_phc": "State Health Mission Hub",
            "latitude": 13.1007,
            "longitude": 77.5963,
        },
    ]

    with get_connection(db_path) as conn:
        for item in demo_users:
            exists = conn.execute(
                "SELECT id FROM users WHERE mobile = ? OR lower(email) = ?",
                (item["mobile"], item["email"]),
            ).fetchone()
            if not exists:
                register_user(
                    full_name=item["full_name"],
                    mobile=item["mobile"],
                    email=item["email"],
                    password=item["password"],
                    confirm_password=item["password"],
                    role=item["role"],
                    asha_worker_id=item["asha_worker_id"],
                    state=item["state"],
                    district=item["district"],
                    city_town=item["city_town"],
                    taluk_block=item["taluk_block"],
                    village_locality=item["village_locality"],
                    pin_code=item["pin_code"],
                    assigned_phc=item["assigned_phc"],
                    latitude=item["latitude"],
                    longitude=item["longitude"],
                    is_verified=1,
                    is_demo=1,
                    db_path=db_path,
                )

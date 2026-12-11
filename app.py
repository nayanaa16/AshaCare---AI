"""AshaCare AI – Intelligent Digital Healthcare Assistant for ASHA Workers."""

from __future__ import annotations

from dotenv import load_dotenv
import streamlit as st

load_dotenv()

st.set_page_config(
    page_title="AshaCare AI – Connected India Smart Community Healthcare",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="auto",
)

from authentication.auth import has_role, verify_session_token
from database.db import init_db, log_audit
from database.seed_data import seed_demo_healthcare_data
from modules.admin_doctor import render_admin_doctor_portal
from modules.auth_pages import render_login_page, render_registration_page
from modules.dashboard import render_workspace_overview
from modules.hospital_locator import render_hospital_locator_page
from modules.landing_page import render_landing_page
from modules.patient_management import render_patient_maternal_child_page
from modules.smart_insights_reports import render_insights_and_reports_page
from modules.ui_helpers import (
    get_logo_data_uri,
    inject_theme_css,
    render_language_selector,
    render_top_navbar,
)
from modules.voice_assistant import render_ai_and_voice_page
from modules.working_area_map import render_location_and_map_page
from services.i18n import SUPPORTED_LANGUAGES, nav_label, role_label, t


def _bootstrap() -> None:
    """Initialize SQLite schema, synthetic demo seed data, language state, and session restoration."""
    if "db_ready" not in st.session_state:
        init_db()
        seed_demo_healthcare_data()
        st.session_state["db_ready"] = True
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "landing"
    if "user" not in st.session_state:
        st.session_state["user"] = None
    if "language" not in st.session_state:
        st.session_state["language"] = "English"

    if st.session_state["user"] is None and "sid" in st.query_params:
        restored = verify_session_token(st.query_params.get("sid", ""))
        if restored:
            st.session_state["user"] = restored
            if restored.get("preferred_language") in SUPPORTED_LANGUAGES:
                st.session_state["language"] = restored["preferred_language"]
            if st.session_state["current_page"] in ("landing", "login", "register"):
                st.session_state["current_page"] = "workspace"
        else:
            del st.query_params["sid"]


def _logout_user() -> None:
    """Log out the current user and clear session tokens."""
    user = st.session_state.get("user")
    if user:
        log_audit(action="USER_LOGOUT", user_id=user.get("id"), entity_type="users", entity_id=str(user.get("id")))
    st.session_state["user"] = None
    st.session_state["current_page"] = "landing"
    st.session_state.pop("workspace_nav_key", None)
    st.session_state.pop("workspace_nav_target", None)
    if "sid" in st.query_params:
        del st.query_params["sid"]
    st.rerun()


def _get_role_nav_keys(role: str) -> list[str]:
    """Return language-independent navigation keys based on user role."""
    keys = [
        "nav_overview",
        "nav_map",
        "nav_hospitals",
        "nav_patients",
        "nav_ai_voice",
        "nav_insights",
    ]
    if role in ("doctor", "admin"):
        keys.append("nav_portal")
    return keys


def _render_authenticated_workspace(user: dict) -> None:
    """Render the authenticated user shell and active multilingual module."""
    role = user.get("role", "asha_worker")
    if not has_role(user, ("asha_worker", "doctor", "admin")):
        st.error("Unauthorized account state. Please sign in again.")
        _logout_user()
        return

    r_label = role_label(role)
    logo_uri = get_logo_data_uri()
    nav_keys = _get_role_nav_keys(role)

    pending_target = st.session_state.pop("workspace_nav_target", None)
    if pending_target and pending_target in nav_keys:
        st.session_state["workspace_nav_key"] = pending_target
    if st.session_state.get("workspace_nav_key") not in nav_keys:
        st.session_state["workspace_nav_key"] = nav_keys[0]

    with st.sidebar:
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:14px;">
                <img src="{logo_uri}" style="width:42px;height:42px;border-radius:10px;background:#fff;padding:3px;"/>
                <div>
                    <div style="font-weight:800;font-size:1.08rem;">{t('app_name')}</div>
                    <div style="font-size:0.76rem;color:#63C7C0;">{r_label}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(f"**{user.get('full_name', '')}**")
        loc_parts = [
            p
            for p in [
                user.get("village_locality"),
                user.get("taluk_block"),
                user.get("district"),
                user.get("state"),
            ]
            if p
        ]
        st.caption("📍 " + (", ".join(loc_parts) if loc_parts else "India"))
        if user.get("assigned_phc"):
            st.caption(f"🏥 {user['assigned_phc']}")

        st.divider()
        render_language_selector(key="sidebar_lang_sel", in_sidebar=True)
        st.divider()
        section_key = st.radio(
            t("workspace_modules"),
            nav_keys,
            format_func=lambda k: nav_label(k),
            key="workspace_nav_key",
        )
        st.divider()
        if st.button(f"🏠 {t('public_home_btn')}", use_container_width=True, key="btn_public_home"):
            st.session_state["current_page"] = "landing"
            st.rerun()
        if st.button(f"🚪 {t('sign_out_btn')}", use_container_width=True, key="btn_signout"):
            _logout_user()

    render_top_navbar()

    if section_key == "nav_overview":
        render_workspace_overview(user)
    elif section_key == "nav_map":
        render_location_and_map_page(user)
    elif section_key == "nav_hospitals":
        render_hospital_locator_page(user)
    elif section_key == "nav_patients":
        render_patient_maternal_child_page(user)
    elif section_key == "nav_ai_voice":
        render_ai_and_voice_page(user)
    elif section_key == "nav_insights":
        render_insights_and_reports_page(user)
    elif section_key == "nav_portal":
        render_admin_doctor_portal(user)


def main() -> None:
    _bootstrap()
    inject_theme_css()

    page = st.session_state.get("current_page", "landing")
    user = st.session_state.get("user")

    if page == "workspace" and not user:
        st.warning(t("auth_required_warn"))
        st.session_state["current_page"] = "login"
        render_login_page()
        return

    if user and page == "workspace":
        _render_authenticated_workspace(user)
    elif page == "login":
        render_login_page()
    elif page == "register":
        render_registration_page()
    else:
        render_landing_page()


if __name__ == "__main__":
    main()

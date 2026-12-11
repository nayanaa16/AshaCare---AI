"""UI styling, asset loaders, language selector, and shared visual components for AshaCare AI."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

from authentication.auth import update_user_language
from services.i18n import (
    LANGUAGE_DISPLAY,
    SUPPORTED_LANGUAGES,
    dir_attr,
    get_active_language,
    is_rtl,
    t,
)

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
CSS_PATH = ASSETS_DIR / "styles.css"


def inject_theme_css() -> None:
    """Inject AshaCare AI custom CSS theme and dynamic RTL support when Urdu is active."""
    if CSS_PATH.exists():
        css_text = CSS_PATH.read_text(encoding="utf-8")
        st.markdown(f"<style>{css_text}</style>", unsafe_allow_html=True)
    if is_rtl():
        st.markdown(
            """
            <style>
                [data-testid="stMainBlockContainer"] .asha-story-card,
                [data-testid="stMainBlockContainer"] .asha-hero-card,
                [data-testid="stMainBlockContainer"] .asha-feature-card,
                [data-testid="stMainBlockContainer"] .asha-auth-panel {
                    direction: rtl;
                    text-align: right;
                }
            </style>
            """,
            unsafe_allow_html=True,
        )


def image_to_data_uri(filename: str) -> str:
    """Load an image from assets/images as a base64 data URI, or return empty string."""
    img_path = IMAGES_DIR / filename
    if not img_path.exists():
        return ""
    ext = img_path.suffix.lower().lstrip(".") or "png"
    mime = "jpeg" if ext in ("jpg", "jpeg") else ext
    encoded = base64.b64encode(img_path.read_bytes()).decode("ascii")
    return f"data:image/{mime};base64,{encoded}"


def get_logo_data_uri() -> str:
    """Return logo data URI, falling back to an inline SVG emblem if logo.png is absent."""
    uri = image_to_data_uri("logo.png")
    if uri:
        return uri
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        '<rect width="120" height="120" rx="28" fill="#14243A"/>'
        '<circle cx="60" cy="60" r="44" fill="#63C7C0" opacity="0.22"/>'
        '<path d="M60 92 C32 74 24 52 36 37 C46 25 57 31 60 40 C63 31 74 25 84 37 C96 52 88 74 60 92 Z" fill="#F07870"/>'
        '<polyline points="26,60 44,60 52,44 62,74 70,54 78,60 94,60" fill="none" stroke="#F2A541" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def render_language_selector(key: str = "global_lang_sel", in_sidebar: bool = False) -> str:
    """Render the 5-language selector and persist choice to session & DB if logged in."""
    current = get_active_language()
    container = st.sidebar if in_sidebar else st
    chosen = container.selectbox(
        f"🌐 {t('select_language')}",
        options=SUPPORTED_LANGUAGES,
        index=SUPPORTED_LANGUAGES.index(current),
        format_func=lambda code: LANGUAGE_DISPLAY[code],
        key=key,
    )
    if chosen != current:
        st.session_state["language"] = chosen
        user = st.session_state.get("user")
        if user and user.get("id"):
            update_user_language(int(user["id"]), chosen)
            user["preferred_language"] = chosen
            st.session_state["user"] = user
        st.rerun()
    return chosen


def render_top_navbar() -> None:
    """Render the colorful AshaCare AI brand banner in the active language."""
    logo_uri = get_logo_data_uri()
    d = dir_attr()
    st.markdown(
        f"""
        <div class="asha-topbar" dir="{d}">
            <div class="asha-brand-wrap">
                <img src="{logo_uri}" alt="AshaCare AI Logo" class="asha-brand-logo"/>
                <div>
                    <div class="asha-brand-title">{t('app_name')}</div>
                    <div class="asha-brand-sub">{t('tagline')}</div>
                </div>
            </div>
            <div class="asha-pill-row">
                <span class="asha-pill pill-saffron">Connected India</span>
                <span class="asha-pill pill-teal">ಕನ್ನಡ · EN · اردو · తెలుగు · தமிழ்</span>
                <span class="asha-pill pill-coral">{t('role_asha_worker')}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

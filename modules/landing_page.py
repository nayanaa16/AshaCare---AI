"""Multilingual Landing Page module for AshaCare AI."""

from __future__ import annotations

import streamlit as st

from modules.ui_helpers import (
    IMAGES_DIR,
    image_to_data_uri,
    render_language_selector,
    render_top_navbar,
)
from services.i18n import dir_attr, t


def _navigate(target: str) -> None:
    st.session_state["current_page"] = target
    st.rerun()


def render_landing_page() -> None:
    """Render the vibrant, responsive 5-language AshaCare AI landing page."""
    render_top_navbar()

    # Quick navigation bar + Language selector
    nav_cols = st.columns([3.6, 1.8, 1.3, 1.4, 1.6])
    with nav_cols[0]:
        st.markdown(
            f"<div style='padding-top:8px;color:#4E5D73;font-weight:600;' dir='{dir_attr()}'>"
            f"🇮🇳 <b>Connected India</b> · {t('hero_badge')}"
            "</div>",
            unsafe_allow_html=True,
        )
    with nav_cols[1]:
        render_language_selector(key="landing_lang_sel", in_sidebar=False)
    with nav_cols[2]:
        st.write("")
        if st.button(f"🔐 {t('btn_login')}", use_container_width=True, key="land_top_login"):
            _navigate("login")
    with nav_cols[3]:
        st.write("")
        if st.button(f"✨ {t('btn_register')}", type="primary", use_container_width=True, key="land_top_reg"):
            _navigate("register")
    with nav_cols[4]:
        st.write("")
        if st.button(f"🧭 {t('btn_explore')}", use_container_width=True, key="land_top_feat"):
            st.session_state["scroll_to_features"] = True

    hero_uri = image_to_data_uri("hero_asha.png") or image_to_data_uri("hero_asha.jpg")
    hero_img_html = (
        f'<div class="asha-hero-img-frame"><img src="{hero_uri}" '
        'alt="Indian ASHA worker using tablet with pregnant mother and child" '
        'style="width:100%;height:390px;object-fit:cover;display:block;"/></div>'
        if hero_uri
        else ""
    )

    col_left, col_right = st.columns([1.22, 1.0], gap="large")
    with col_left:
        st.markdown(
            f"""
            <div class="asha-hero-card" dir="{dir_attr()}">
                <div class="asha-hero-badge">🩺 {t('hero_badge')}</div>
                <h1 class="asha-hero-title">
                    <span class="asha-hero-highlight">{t('hero_headline')}</span>
                </h1>
                <p class="asha-hero-desc">{t('hero_desc')}</p>
                <div class="asha-hero-stats">
                    <div class="asha-stat-mini">
                        <strong>28 + 8</strong>
                        <span>States &amp; UTs Coverage</span>
                    </div>
                    <div class="asha-stat-mini">
                        <strong>5 Languages</strong>
                        <span>ಕನ್ನಡ · EN · اردو · తెలుగు · தமிழ்</span>
                    </div>
                    <div class="asha-stat-mini">
                        <strong>PHC / CHC</strong>
                        <span>OpenStreetMap Facility Finder</span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")
        cta1, cta2, cta3 = st.columns(3)
        with cta1:
            if st.button(f"🚀 {t('btn_register')}", type="primary", use_container_width=True, key="hero_reg"):
                _navigate("register")
        with cta2:
            if st.button(f"🔑 {t('btn_login')}", use_container_width=True, key="hero_login"):
                _navigate("login")
        with cta3:
            if st.button(f"✨ {t('btn_explore')}", use_container_width=True, key="hero_explore"):
                st.session_state["scroll_to_features"] = True

    with col_right:
        if hero_img_html:
            st.markdown(hero_img_html, unsafe_allow_html=True)
        elif (IMAGES_DIR / "hero_asha.png").exists():
            st.image(str(IMAGES_DIR / "hero_asha.png"), use_container_width=True)
        st.markdown(
            f"""
            <div dir="{dir_attr()}" style="margin-top:10px;background:#FFFFFF;border-radius:16px;padding:12px 16px;
                 border-left:5px solid #63C7C0;box-shadow:0 8px 20px rgba(20,36,58,0.08);">
                <b style="color:#14243A;">{t('app_name')}</b><br/>
                <span style="color:#4E5D73;font-size:0.88rem;">{t('tagline')}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="asha-section-header" id="features" dir="{dir_attr()}">
            <div class="asha-section-eyebrow">{t('btn_explore')}</div>
            <h2 style="font-size:2rem;margin:0;">{t('feat_section_title')}</h2>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.pop("scroll_to_features", False):
        st.toast(t("feat_section_title"), icon="🩺")

    features = [
        ("🤖", t("feat_1_title"), "Gemini AI maternal, child, nutrition, and scheme education in 5 languages with medical safety guardrails.", "accent-saffron", "icon-saffron"),
        ("📋", t("feat_2_title"), "Auto-generated IDs, duplicate prevention, QR health cards, visit notes, and PDF/CSV exports.", "accent-teal", "icon-teal"),
        ("🤰", t("feat_3_title"), "LMP-to-EDD calculation, gestational week tracking, ANC/PNC visits, newborn logs, and growth checks.", "accent-coral", "icon-coral"),
        ("🎙️", t("feat_4_title"), "Kannada, English, Urdu, Telugu & Tamil voice recognition and read-back for queries, search, and registration.", "accent-navy", "icon-navy"),
        ("🏥", t("feat_5_title"), "Interactive India map with OpenStreetMap & Overpass discovery for PHCs, CHCs, and Government Hospitals.", "accent-teal", "icon-teal"),
        ("💉", t("feat_6_title"), "Indian UIP immunization schedules, missed-dose alerts, follow-up reminders, and authorized confirmation.", "accent-saffron", "icon-saffron"),
    ]

    for row_start in (0, 3):
        cols = st.columns(3, gap="medium")
        for idx, col in enumerate(cols):
            icon, title, desc, card_cls, icon_cls = features[row_start + idx]
            with col:
                st.markdown(
                    f"""
                    <div class="asha-feature-card {card_cls}" dir="{dir_attr()}">
                        <div class="asha-feature-icon {icon_cls}">{icon}</div>
                        <div class="asha-feature-title">{title}</div>
                        <div class="asha-feature-text">{desc}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        st.write("")

    voice_uri = image_to_data_uri("asha_voice_care.png") or image_to_data_uri("asha_voice_care.jpg")
    impact_uri = image_to_data_uri("community_impact.png") or image_to_data_uri("community_impact.jpg")

    about_col1, about_col2 = st.columns(2, gap="large")
    with about_col1:
        voice_img_tag = (
            f'<img src="{voice_uri}" alt="ASHA worker using voice assistant with family" '
            'style="width:100%;height:240px;object-fit:cover;border-radius:16px;margin-bottom:16px;"/>'
            if voice_uri
            else ""
        )
        st.markdown(
            f"""
            <div class="asha-story-card" dir="{dir_attr()}">
                {voice_img_tag}
                <div class="asha-section-eyebrow">About AshaCare AI</div>
                <h3 style="margin:6px 0 10px 0;">{t('feat_4_title')}</h3>
                <p style="color:#4E5D73;line-height:1.6;">{t('hero_desc')}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with about_col2:
        impact_img_tag = (
            f'<img src="{impact_uri}" alt="Connected India community healthcare impact" '
            'style="width:100%;height:240px;object-fit:cover;border-radius:16px;margin-bottom:16px;"/>'
            if impact_uri
            else ""
        )
        st.markdown(
            f"""
            <div class="asha-story-card" dir="{dir_attr()}">
                {impact_img_tag}
                <div class="asha-section-eyebrow">Healthcare Impact</div>
                <h3 style="margin:6px 0 10px 0;">Connected Village-to-PHC Continuum</h3>
                <p style="color:#4E5D73;line-height:1.6;">
                    Connecting rural households, ASHA workers, Primary Health Centres, Medical Officers,
                    and Health Administrators across Karnataka and India.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="asha-cta-banner" dir="{dir_attr()}">
            <h2 style="color:#FFFFFF;font-size:2.05rem;margin:0 0 8px 0;">{t('cta_headline')}</h2>
            <p style="color:#FFF7EC;max-width:650px;margin:0 auto 14px auto;font-size:1.02rem;">{t('tagline')}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    _, c2, c3, _ = st.columns([1.2, 1.4, 1.4, 1.2])
    with c2:
        if st.button(f"🔐 {t('btn_login')}", type="primary", use_container_width=True, key="cta_login"):
            _navigate("login")
    with c3:
        if st.button(f"📝 {t('btn_register')}", use_container_width=True, key="cta_reg"):
            _navigate("register")

    st.markdown(
        f"""
        <div class="asha-footer" dir="{dir_attr()}">
            <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:16px;align-items:center;">
                <div>
                    <b style="color:#FFFFFF;font-size:1rem;">{t('app_name')}</b> ·
                    <span style="color:#63C7C0;">{t('tagline')}</span>
                </div>
                <div style="color:#F2A541;font-weight:600;">
                    Educational Health Companion — Consult qualified Medical Officers for diagnosis or prescriptions.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

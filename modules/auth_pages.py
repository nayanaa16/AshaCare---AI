"""Multilingual Login and Registration pages for AshaCare AI."""

from __future__ import annotations

import streamlit as st

from authentication.auth import (
    ROLES,
    authenticate_user,
    create_session_token,
    register_user,
    reset_password,
)
from modules.ui_helpers import (
    get_logo_data_uri,
    render_language_selector,
    render_top_navbar,
)
from services.i18n import (
    LANGUAGE_DISPLAY,
    SUPPORTED_LANGUAGES,
    dir_attr,
    get_active_language,
    role_label,
    t,
)
from services.india_states import INDIA_STATES_AND_UTS


def _go(page: str) -> None:
    st.session_state["current_page"] = page
    st.rerun()


def _apply_user_session(user: dict, remember: bool = True) -> None:
    st.session_state["user"] = user
    pref_lang = user.get("preferred_language")
    if pref_lang in SUPPORTED_LANGUAGES:
        st.session_state["language"] = pref_lang
    st.session_state["current_page"] = "workspace"
    if remember:
        st.query_params["sid"] = create_session_token(user["id"], user["role"])
    elif "sid" in st.query_params:
        del st.query_params["sid"]


def render_login_page() -> None:
    """Render the themed, 5-language AshaCare AI Login page."""
    render_top_navbar()
    logo_uri = get_logo_data_uri()

    top_l, top_mid, top_r = st.columns([3.0, 1.8, 1.2])
    with top_mid:
        render_language_selector(key="login_lang_sel", in_sidebar=False)
    with top_r:
        st.write("")
        if st.button(f"← {t('back_home')}", use_container_width=True, key="login_back_home"):
            _go("landing")

    st.markdown(
        f"""
        <div class="asha-auth-banner" dir="{dir_attr()}">
            <div style="display:flex;align-items:center;gap:16px;">
                <img src="{logo_uri}" alt="AshaCare AI" style="width:58px;height:58px;border-radius:14px;background:#fff;padding:4px;"/>
                <div>
                    <h2 style="color:#FFFFFF;margin:0;">{t('welcome_back')}</h2>
                    <p style="color:#CFE6F7;margin:4px 0 0 0;">{t('tagline')}</p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.25, 1.0], gap="large")

    with left:
        with st.container(border=True):
            st.subheader(t("sign_in"))

            identifier = st.text_input(
                t("login_ident_label"),
                placeholder="e.g. 9845011111, name@example.com, or ASHA-KA-MYS-101",
                key="login_identifier",
            )
            show_pwd = st.checkbox(t("show_password"), key="login_show_pwd")
            password = st.text_input(
                t("password_label"),
                type="default" if show_pwd else "password",
                placeholder="Enter password",
                key="login_password",
            )
            remember_me = st.checkbox(t("remember_me"), value=True, key="login_remember")

            b1, b2 = st.columns(2)
            with b1:
                if st.button(f"🔐 {t('sign_in')}", type="primary", use_container_width=True, key="btn_signin"):
                    ok, msg, user = authenticate_user(identifier, password)
                    if ok and user:
                        _apply_user_session(user, remember=remember_me)
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)
            with b2:
                if st.button(f"✨ {t('create_account')}", use_container_width=True, key="btn_goto_register"):
                    _go("register")

            with st.expander(t("forgot_password")):
                fp_ident = st.text_input(t("login_ident_label"), key="fp_ident")
                fp_new = st.text_input(t("password_label"), type="password", key="fp_new")
                fp_conf = st.text_input(t("confirm_password_label"), type="password", key="fp_conf")
                if st.button("Reset Password", key="btn_reset_pwd"):
                    ok, msg = reset_password(fp_ident, fp_new, fp_conf)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

    with right:
        st.markdown(
            f"""
            <div class="asha-story-card" dir="{dir_attr()}" style="border-top:5px solid #63C7C0;padding:24px;">
                <h4 style="margin:0 0 8px 0;color:#14243A;">🩺 {t('create_account')}</h4>
                <p style="font-size:0.92rem;color:#4E5D73;line-height:1.6;margin-bottom:12px;">
                    New ASHA Workers, Doctors / Medical Officers, and Administrators can register
                    with their verified State, District, Taluk, Village, and Assigned PHC details.
                </p>
                <ul style="font-size:0.86rem;color:#14243A;padding-left:18px;margin-bottom:0;line-height:1.65;">
                    <li><b>{role_label('asha_worker')}:</b> Doorstep patient, maternal &amp; child tracking</li>
                    <li><b>{role_label('doctor')}:</b> Referral review &amp; clinical consultation notes</li>
                    <li><b>{role_label('admin')}:</b> Staff verification, area assignment &amp; analytics</li>
                    <li><b>5 Languages:</b> English, ಕನ್ನಡ, اردو, తెలుగు, தமிழ்</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.write("")
        if st.button(f"📝 {t('create_account')}", type="primary", use_container_width=True, key="login_side_register"):
            _go("register")


def render_registration_page() -> None:
    """Render the themed, 5-language AshaCare AI Registration page."""
    render_top_navbar()
    logo_uri = get_logo_data_uri()

    top_l, top_mid, top_r = st.columns([3.0, 1.8, 1.2])
    with top_mid:
        render_language_selector(key="reg_lang_sel", in_sidebar=False)
    with top_r:
        st.write("")
        if st.button(f"← {t('back_home')}", use_container_width=True, key="reg_back_home"):
            _go("landing")

    st.markdown(
        f"""
        <div class="asha-auth-banner" dir="{dir_attr()}">
            <div style="display:flex;align-items:center;gap:16px;">
                <img src="{logo_uri}" alt="AshaCare AI" style="width:56px;height:56px;border-radius:14px;background:#fff;padding:4px;"/>
                <div>
                    <h2 style="color:#FFFFFF;margin:0;">{t('create_account')}</h2>
                    <p style="color:#CFE6F7;margin:4px 0 0 0;">{t('tagline')}</p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        c1, c2 = st.columns(2, gap="medium")
    with c1:
        role_keys = list(ROLES.keys())
        role_key = st.selectbox(
            t("role_label"),
            options=role_keys,
            format_func=lambda k: role_label(k),
            index=0,
            key="reg_role",
        )
        full_name = st.text_input(t("full_name_label"), placeholder="e.g. Lakshmi Devi", key="reg_name")
        id_label = "ASHA Worker ID *" if role_key == "asha_worker" else "Medical / Staff ID (Optional)"
        asha_worker_id = st.text_input(id_label, placeholder="e.g. ASHA-KA-MYS-204", key="reg_asha_id")
        mobile = st.text_input(t("mobile_label"), placeholder="10-digit Indian mobile", key="reg_mobile")
        email = st.text_input(t("email_label"), placeholder="name@example.com", key="reg_email")
        pref_lang = st.selectbox(
            t("preferred_lang_label"),
            options=SUPPORTED_LANGUAGES,
            index=SUPPORTED_LANGUAGES.index(get_active_language()),
            format_func=lambda code: LANGUAGE_DISPLAY[code],
            key="reg_pref_lang",
        )

    with c2:
        st.text_input("Country", value="India", disabled=True, key="reg_country")
        states = sorted(INDIA_STATES_AND_UTS.keys())
        default_state_idx = states.index("Karnataka") if "Karnataka" in states else 0
        state = st.selectbox(f"{t('state_label')} *", options=states, index=default_state_idx, key="reg_state")
        districts = INDIA_STATES_AND_UTS.get(state, [])
        district_choice = st.selectbox(
            f"{t('district_label')} *",
            options=districts + ["Other (Enter Manually)"],
            key="reg_district_sel",
        )
        if district_choice == "Other (Enter Manually)":
            district = st.text_input("Enter District Name *", key="reg_district_manual")
        else:
            district = district_choice

        city_town = st.text_input(t("city_label"), placeholder="e.g. Nanjangud", key="reg_city")
        taluk_block = st.text_input(t("taluk_label"), placeholder="e.g. Nanjangud Taluk", key="reg_taluk")

    c3, c4, c5 = st.columns(3, gap="medium")
    with c3:
        village_locality = st.text_input(t("village_label"), placeholder="e.g. Hullahalli", key="reg_village")
    with c4:
        pin_code = st.text_input(t("pin_label"), placeholder="6-digit PIN", key="reg_pin")
    with c5:
        assigned_phc = st.text_input(t("phc_label"), placeholder="e.g. Hullahalli PHC", key="reg_phc")

    p1, p2, _ = st.columns([1.2, 1.2, 0.8])
    with p1:
        show_reg_pwd = st.checkbox(t("show_password"), key="reg_show_pwd")
        password = st.text_input(
            f"{t('password_label')} *",
            type="default" if show_reg_pwd else "password",
            placeholder="Minimum 6 characters",
            key="reg_pwd",
        )
    with p2:
        st.write("")
        st.write("")
        confirm_password = st.text_input(
            f"{t('confirm_password_label')} *",
            type="default" if show_reg_pwd else "password",
            placeholder="Re-enter password",
            key="reg_conf_pwd",
        )

    b_sub, b_login = st.columns([1.5, 1])
    with b_sub:
        if st.button(f"✅ {t('create_account')}", type="primary", use_container_width=True, key="btn_register_submit"):
            ok, msg, user = register_user(
                full_name=full_name,
                mobile=mobile,
                email=email,
                password=password,
                confirm_password=confirm_password,
                role=role_key,
                asha_worker_id=asha_worker_id,
                state=state,
                district=district,
                city_town=city_town,
                taluk_block=taluk_block,
                village_locality=village_locality,
                pin_code=pin_code,
                assigned_phc=assigned_phc,
                preferred_language=pref_lang,
            )
            if ok and user:
                _apply_user_session(user, remember=True)
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
    with b_login:
        if st.button(t("sign_in"), use_container_width=True, key="btn_goto_login"):
            _go("login")

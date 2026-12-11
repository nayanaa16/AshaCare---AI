"""Phase 6: 5-Language AI Health Assistant & Multilingual Voice Assistant UI."""

from __future__ import annotations

from datetime import date

import streamlit as st
import streamlit.components.v1 as components

from database.db import get_connection, utc_now
from services.gemini_service import (
    ask_gemini_health_assistant,
    get_gemini_api_key,
    transcribe_audio_with_gemini,
)
from services.i18n import (
    LANGUAGE_DISPLAY,
    SPEECH_LANG_CODES,
    SUPPORTED_LANGUAGES,
    dir_attr,
    get_active_language,
    render_rtl_markdown,
    t,
)
from services.patient_service import list_patients, register_patient
from services.speech_service import build_web_speech_widget_html, detect_voice_intent


def render_ai_and_voice_page(user: dict) -> None:
    """Render the 5-language Gemini AI Health Assistant and Voice Assistant."""
    key_ready = bool(get_gemini_api_key())
    key_badge = "🟢 Gemini API Connected" if key_ready else "🟡 Fallback Mode (Set GEMINI_API_KEY in .env for live Gemini)"

    st.markdown(
        f"""
        <div class="asha-hero-card" style="padding:22px 28px;" dir="{dir_attr()}">
            <div class="asha-hero-badge">🎙️ {t('nav_ai_voice')} · {key_badge}</div>
            <h2 style="color:#FFFFFF;margin:4px 0 6px 0;">{t('ai_voice_title')}</h2>
            <p style="color:#DCE8F5;margin:0;">
                Supports Kannada (ಕನ್ನಡ), English, Urdu (اردو), Telugu (తెలుగు), and Tamil (தமிழ்)
                for health guidance, location/PHC queries, patient search, and voice workflows.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")

    tab_voice, tab_chat = st.tabs([f"🎙️ {t('tab_voice')}", f"💬 {t('tab_chat')}"])

    with tab_voice:
        _render_voice_assistant(user)

    with tab_chat:
        _render_ai_chat(user)


def _render_ai_chat(user: dict) -> None:
    active_lang = get_active_language()
    c_lang, c_clear = st.columns([2.5, 1])
    lang = c_lang.selectbox(
        "AI Response Language",
        options=SUPPORTED_LANGUAGES,
        index=SUPPORTED_LANGUAGES.index(active_lang),
        format_func=lambda c: LANGUAGE_DISPLAY[c],
        key="ai_chat_lang",
    )
    if c_clear.button("🧹 Clear Chat", use_container_width=True, key="btn_clear_chat"):
        st.session_state["ai_chat_history"] = []
        st.rerun()

    if "ai_chat_history" not in st.session_state:
        st.session_state["ai_chat_history"] = []

    sample_map = {
        "English": [
            "What precautions should a pregnant woman take?",
            "When should a newborn receive vaccinations?",
            "What are the warning signs during pregnancy?",
            "Where is my assigned PHC and working location?",
        ],
        "Kannada": [
            "ಗರ್ಭಿಣಿಯರು ಯಾವ ಮುನ್ನೆಚ್ಚರಿಕೆಗಳನ್ನು ತೆಗೆದುಕೊಳ್ಳಬೇಕು?",
            "ನವಜಾತ ಶಿಶುವಿಗೆ ಲಸಿಕೆಗಳು ಯಾವಾಗ ಬೇಕು?",
            "ಗರ್ಭಾವಸ್ಥೆಯಲ್ಲಿ ತುರ್ತು ಅಪಾಯದ ಲಕ್ಷಣಗಳು ಯಾವುವು?",
            "ನನ್ನ ಕಾರ್ಯಸ್ಥಳದ PHC ಮಾಹಿತಿ ಏನು?",
        ],
        "Urdu": [
            "حاملہ خواتین کو کون سی احتیاطی تدابیر اختیار کرنی چاہئیں؟",
            "نوزائیدہ بچے کو ویکسین کب لگوانی چاہیے؟",
            "حمل کے دوران خطرے کی علامات کیا ہیں؟",
            "میرا پی ایچ سی اور مقام کہاں ہے؟",
        ],
        "Telugu": [
            "గర్భిణీ స్త్రీ ఎలాంటి జాగ్రత్తలు తీసుకోవాలి?",
            "నవజాత శిశువుకు టీకాలు ఎప్పుడు వేయాలి?",
            "గర్భధారణలో ప్రమాద సంకేతాలు ఏమిటి?",
            "నా PHC మరియు పని స్థలం వివరాలు ఏమిటి?",
        ],
        "Tamil": [
            "கர்ப்பிணிப் பெண் என்ன முன்னெச்சரிக்கைகள் எடுக்க வேண்டும்?",
            "பிறந்த குழந்தைக்கு எப்போது தடுப்பூசி போட வேண்டும்?",
            "கர்ப்ப காலத்தில் அவசர அறிகுறிகள் என்ன?",
            "எனது PHC மற்றும் பணி இடம் எங்கே உள்ளது?",
        ],
    }

    st.caption("Quick Sample Questions:")
    q_cols = st.columns(2)
    for idx, q_text in enumerate(sample_map.get(lang, sample_map["English"])):
        if q_cols[idx % 2].button(q_text, use_container_width=True, key=f"sample_q_{idx}"):
            st.session_state["pending_chat_q"] = q_text

    audio_file = st.audio_input(f"🎙️ Record Voice Question ({lang})", key="chat_audio_in")
    if audio_file is not None:
        audio_bytes = audio_file.getvalue()
        if st.session_state.get("last_chat_audio_len") != len(audio_bytes):
            st.session_state["last_chat_audio_len"] = len(audio_bytes)
            ok_tr, tr_text, tr_note = transcribe_audio_with_gemini(audio_bytes, language=lang)
            if ok_tr and tr_text:
                st.info(f"Recognized Speech: **{tr_text}** ({tr_note})")
                st.session_state["pending_chat_q"] = tr_text
            else:
                st.warning(tr_note)

    typed_q = st.chat_input(f"Ask a health, scheme, or PHC location question in {lang}...")
    user_q = typed_q or st.session_state.pop("pending_chat_q", None)

    if user_q:
        st.session_state["ai_chat_history"].append({"role": "user", "content": user_q})
        res = ask_gemini_health_assistant(
            user_q,
            language=lang,
            history=st.session_state["ai_chat_history"][:-1],
            user=user,
        )
        st.session_state["ai_chat_history"].append(
            {"role": "assistant", "content": res["reply"], "note": res["status_note"], "lang": lang}
        )

    for msg in st.session_state["ai_chat_history"]:
        with st.chat_message(msg["role"]):
            msg_lang = msg.get("lang", lang)
            if msg_lang == "Urdu":
                st.markdown(render_rtl_markdown(msg["content"], "Urdu"), unsafe_allow_html=True)
            else:
                st.markdown(msg["content"])
            if msg.get("note"):
                st.caption(msg["note"])


def _render_voice_assistant(user: dict) -> None:
    active_lang = get_active_language()
    vc1, vc2 = st.columns([2, 1])
    voice_lang = vc1.selectbox(
        "Voice Language (STT & TTS)",
        options=SUPPORTED_LANGUAGES,
        index=SUPPORTED_LANGUAGES.index(active_lang),
        format_func=lambda c: f"{LANGUAGE_DISPLAY[c]} [{SPEECH_LANG_CODES[c]}]",
        key="voice_lang_sel",
    )
    lang_code = SPEECH_LANG_CODES[voice_lang]
    auto_tts = vc2.checkbox("Auto-speak response", value=True, key="voice_auto_tts")

    last_tts = st.session_state.get("voice_last_reply", "")
    components.html(
        build_web_speech_widget_html(lang_code=lang_code, text_to_speak=last_tts, auto_speak=auto_tts),
        height=150,
    )

    mic_audio = st.audio_input(
        f"🎙️ Record Voice Command / Query ({voice_lang}) — requires GEMINI_API_KEY for audio transcription",
        key="voice_mic_recorder",
    )
    if mic_audio is not None:
        raw_bytes = mic_audio.getvalue()
        if st.session_state.get("last_voice_audio_len") != len(raw_bytes):
            st.session_state["last_voice_audio_len"] = len(raw_bytes)
            ok_tr, tr_text, tr_note = transcribe_audio_with_gemini(raw_bytes, language=voice_lang)
            if ok_tr and tr_text:
                st.success(f"Recognized: **{tr_text}**")
                _handle_voice_utterance(tr_text, voice_lang, user)
            else:
                st.warning(tr_note)

    ex_map = {
        "English": [("Register Patient", "Register new patient"), ("Search Lakshmi", "Search patient Lakshmi"), ("Ask Pregnancy Q", "What precautions should a pregnant woman take?"), ("Open PHC Map", "Open Hospital Locator")],
        "Kannada": [("ಹೊಸ ರೋಗಿ ನೋಂದಣಿ", "ಹೊಸ ರೋಗಿಯನ್ನು ನೋಂದಾಯಿಸಬೇಕು."), ("ರೋಗಿ ಹುಡುಕಿ", "ರೋಗಿ ಹುಡುಕಿ Lakshmi"), ("ಗರ್ಭಿಣಿ ಮಾಹಿತಿ", "ಗರ್ಭಿಣಿಯರು ಯಾವ ಮುನ್ನೆಚ್ಚರಿಕೆ ತೆಗೆದುಕೊಳ್ಳಬೇಕು?"), ("ಆಸ್ಪತ್ರೆ ನಕ್ಷೆ", "Open Hospital Locator")],
        "Urdu": [("نیا مریض رجسٹر", "نیا مریض رجسٹر کریں"), ("مریض تلاش", "مریض تلاش Lakshmi"), ("حمل کی رہنمائی", "حاملہ خواتین کی احتیاطی تدابیر کیا ہیں؟"), ("اسپتال نقشہ", "Open Hospital Locator")],
        "Telugu": [("కొత్త రోగి నమోదు", "కొత్త రోగి నమోదు చేయండి"), ("రోగిని వెతకండి", "రోగిని వెతకండి Lakshmi"), ("గర్భిణీ సమాచారం", "గర్భిణీ స్త్రీ ఎలాంటి జాగ్రత్తలు తీసుకోవాలి?"), ("ఆసుపత్రి మ్యాప్", "Open Hospital Locator")],
        "Tamil": [("புதிய நோயாளி பதிவு", "புதிய நோயாளி பதிவு செய்க"), ("நோயாளி தேடு", "நோயாளி தேடு Lakshmi"), ("கர்ப்பிணி தகவல்", "கர்ப்பிணிப் பெண் என்ன முன்னெச்சரிக்கைகள் எடுக்க வேண்டும்?"), ("மருத்துவமனை தேடல்", "Open Hospital Locator")],
    }
    st.caption("Test Voice Commands or Type Fallback:")
    ex_cols = st.columns(4)
    for idx, (lbl, cmd) in enumerate(ex_map.get(voice_lang, ex_map["English"])):
        if ex_cols[idx].button(lbl, use_container_width=True, key=f"v_ex_{idx}"):
            _handle_voice_utterance(cmd, voice_lang, user)

    cmd_col, btn_col = st.columns([4, 1])
    typed_cmd = cmd_col.text_input(
        "Voice Command / Query Text Input (Fallback)",
        placeholder=f"Type or paste speech text in {voice_lang}...",
        key="voice_text_fallback",
    )
    if btn_col.button("▶ Send", type="primary", use_container_width=True, key="btn_voice_send"):
        if typed_cmd.strip():
            _handle_voice_utterance(typed_cmd.strip(), voice_lang, user)

    reg_flow = st.session_state.get("voice_reg_flow")
    if reg_flow and reg_flow.get("active"):
        _render_voice_registration_wizard(reg_flow, voice_lang, user)

    if st.session_state.get("voice_last_reply"):
        reply_html = render_rtl_markdown(st.session_state["voice_last_reply"], voice_lang)
        st.markdown(
            f"""
            <div class="asha-story-card" style="padding:18px 22px;border-left:6px solid #63C7C0;margin-top:10px;">
                <b style="color:#14243A;">🗣️ {t('tab_voice')} ({voice_lang}):</b><br/>
                <div style="margin-top:6px;color:#14243A;line-height:1.6;">{reply_html}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _handle_voice_utterance(text: str, lang_name: str, user: dict) -> None:
    prompts_name = {
        "English": "Sure, let's register a new patient. Please tell me the patient's full name.",
        "Kannada": "ದಯವಿಟ್ಟು ರೋಗಿಯ ಹೆಸರನ್ನು ಹೇಳಿ.",
        "Urdu": "براہ کرم مریض کا پورا نام بتائیں۔",
        "Telugu": "దయచేసి రోగి పూర్తి పేరు చెప్పండి.",
        "Tamil": "தயவுசெய்து நோயாளியின் முழுப் பெயரைச் சொல்லுங்கள்.",
    }
    prompts_age = {
        "English": "Got it. Please tell me the patient's age.",
        "Kannada": "ದಯವಿಟ್ಟು ರೋಗಿಯ ವಯಸ್ಸನ್ನು ತಿಳಿಸಿ.",
        "Urdu": "شکریہ۔ براہ کرم مریض کی عمر بتائیں۔",
        "Telugu": "ధన్యవాదాలు. దయచేసి రోగి వయస్సు చెప్పండి.",
        "Tamil": "நன்றி. தயவுசெய்து நோயாளியின் வயதைச் சொல்லுங்கள்.",
    }
    prompts_vil = {
        "English": "Please tell me the village or locality name.",
        "Kannada": "ದಯವಿಟ್ಟು ಗ್ರಾಮ ಅಥವಾ ಬಡಾವಣೆಯ ಹೆಸರನ್ನು ಹೇಳಿ.",
        "Urdu": "براہ کرم گاؤں یا محلے کا نام بتائیں۔",
        "Telugu": "దయచేసి గ్రామం లేదా ప్రాంతం పేరు చెప్పండి.",
        "Tamil": "தயவுசெய்து கிராமம் அல்லது பகுதியின் பெயரைச் சொல்லுங்கள்.",
    }

    reg_flow = st.session_state.get("voice_reg_flow")
    if reg_flow and reg_flow.get("active"):
        step = reg_flow["step"]
        if step == "name":
            reg_flow["data"]["full_name"] = text
            reg_flow["step"] = "age"
            st.session_state["voice_last_reply"] = prompts_age.get(lang_name, prompts_age["English"])
        elif step == "age":
            digits = "".join(c for c in text if c.isdigit())
            reg_flow["data"]["age"] = int(digits) if digits else 25
            reg_flow["step"] = "village"
            st.session_state["voice_last_reply"] = prompts_vil.get(lang_name, prompts_vil["English"])
        elif step == "village":
            reg_flow["data"]["city_village"] = text
            reg_flow["step"] = "confirm"
            d = reg_flow["data"]
            st.session_state["voice_last_reply"] = (
                f"Read-back: Name: {d['full_name']}, Age: {d['age']}, Village: {d['city_village']}. "
                "Please verify below and click Confirm & Save."
            )
        return

    intent, payload = detect_voice_intent(text)
    if intent == "register_patient":
        st.session_state["voice_reg_flow"] = {
            "active": True,
            "step": "name",
            "data": {
                "full_name": "",
                "age": 25,
                "gender": "Female",
                "city_village": user.get("village_locality") or "",
                "district": user.get("district") or "Mysuru",
                "state": user.get("state") or "Karnataka",
                "mobile": "",
                "consent_recorded": True,
            },
        }
        st.session_state["voice_last_reply"] = prompts_name.get(lang_name, prompts_name["English"])
    elif intent == "search_patient":
        hits = list_patients(user, search=payload)
        if hits:
            names = ", ".join(f"{h['full_name']} ({h['patient_uid']})" for h in hits[:5])
            st.session_state["voice_last_reply"] = f"Found {len(hits)} matching patient(s): {names}"
        else:
            st.session_state["voice_last_reply"] = f"No patient records matched '{payload}'."
    elif intent == "log_followup":
        pats = list_patients(user)
        if pats:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO home_visits (patient_id, asha_id, visit_date, visit_type, observations, created_at) VALUES (?, ?, ?, 'Voice Follow-up', ?, ?)",
                    (pats[0]["id"], user["id"], date.today().isoformat(), payload, utc_now()),
                )
            st.session_state["voice_last_reply"] = f"Logged follow-up note for {pats[0]['full_name']}: {payload}"
    elif intent == "navigate":
        st.session_state["workspace_nav_target"] = payload
        st.session_state["voice_last_reply"] = f"Navigating to {t(payload, lang_name)}..."
        st.rerun()
    else:
        res = ask_gemini_health_assistant(payload, language=lang_name, user=user)
        st.session_state["voice_last_reply"] = res["reply"]


def _render_voice_registration_wizard(reg_flow: dict, lang_name: str, user: dict) -> None:
    st.markdown("---")
    st.subheader(f"🗣️ Conversational Voice Patient Registration ({lang_name})")
    d = reg_flow["data"]
    c1, c2, c3, c4 = st.columns(4)
    d["full_name"] = c1.text_input("Patient Name", value=d.get("full_name", ""), key="vreg_name")
    d["age"] = c2.number_input("Age", min_value=0, max_value=120, value=int(d.get("age", 25)), key="vreg_age")
    d["gender"] = c3.selectbox("Gender", ["Female", "Male", "Other"], key="vreg_gender")
    d["city_village"] = c4.text_input("Village / Locality", value=d.get("city_village", ""), key="vreg_vil")
    d["mobile"] = st.text_input("Mobile (Optional)", value=d.get("mobile", ""), key="vreg_mob")

    b1, b2 = st.columns(2)
    if b1.button("✅ Confirm & Save Patient Record", type="primary", key="btn_vreg_confirm"):
        ok, msg, _ = register_patient(d, user_id=user["id"])
        if ok:
            st.success(msg)
            st.session_state["voice_last_reply"] = f"Patient {d['full_name']} saved successfully."
            st.session_state["voice_reg_flow"] = None
            st.rerun()
        else:
            st.error(msg)
    if b2.button("❌ Cancel Voice Registration", key="btn_vreg_cancel"):
        st.session_state["voice_reg_flow"] = None
        st.rerun()

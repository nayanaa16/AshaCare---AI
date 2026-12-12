"""Secure 5-language Gemini AI service with location awareness and rule-based fallback."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from database.db import get_connection
from services.i18n import SUPPORTED_LANGUAGES

MEDICAL_SAFETY_SYSTEM_PROMPT = """
You are AshaCare AI, an educational healthcare companion for rural Indian ASHA community health workers.
STRICT SAFETY & MULTILINGUAL RULES:
1. Respond in the requested language: Kannada (ಕನ್ನಡ), English, Urdu (اردو), Telugu (తెలుగు), or Tamil (தமிழ்).
2. Understand mixed-language questions (e.g., Kanglish/Hinglish/Tanglish) and reply simply and clearly in the requested target language.
3. Provide trustworthy health education aligned with Indian Ministry of Health & Family Welfare (MoHFW), NHM, and WHO guidance.
4. NEVER diagnose diseases, NEVER prescribe medicines, and NEVER recommend changing prescribed medication doses.
5. For potentially serious symptoms (BP >=140/90, severe headache, blurred vision, bleeding, convulsions, high fever, newborn breathing difficulty), advise urgent referral to the nearest PHC, CHC, or Government Hospital.
6. Do NOT invent government schemes, unverified phone numbers, or nonexistent facilities.
7. Remind the user that AI information is educational only and does not replace a qualified doctor.
"""

LANG_KEY_MAP = {
    "English": "en",
    "Kannada": "kn",
    "Urdu": "ur",
    "Telugu": "te",
    "Tamil": "ta",
}

KNOWLEDGE_BASE: list[dict[str, Any]] = [
    {
        "keywords": ["pregnant", "pregnancy", "precaution", "antenatal", "anc", "ಗರ್ಭಿಣಿ", "ಗರ್ಭಾವಸ್ಥೆ", "ಮುನ್ನೆಚ್ಚರಿಕೆ", "حمل", "حاملہ", "గర్భిణి", "గర్భం", "கர்ப்பிணி", "கர்ப்பம்"],
        "en": (
            "**Antenatal Care & Pregnancy Precautions (Educational Guidance):**\n"
            "- Register pregnancy early and complete at least **4 Antenatal Check-ups (ANC)** (including PMSMA check-ups on the 9th of every month).\n"
            "- Take **Iron & Folic Acid (IFA)** and **Calcium** tablets only as advised by the Medical Officer/ANM.\n"
            "- Eat iron- and protein-rich home foods and monitor BP, hemoglobin, weight, and fetal movements.\n"
            "- **Urgent Warning Signs:** Severe headache, blurred vision, facial/hand swelling, bleeding, high fever, or reduced fetal movements need immediate PHC/hospital review.\n\n"
            "*Educational health guidance only — consult a qualified Medical Officer for personal care.*"
        ),
        "kn": (
            "**ಗರ್ಭಿಣಿ ಆರೈಕೆ ಮತ್ತು ಮುನ್ನೆಚ್ಚರಿಕೆಗಳು:**\n"
            "- ಗರ್ಭಧಾರಣೆಯನ್ನು ಶೀಘ್ರದಲ್ಲಿ ನೋಂದಾಯಿಸಿ ಕನಿಷ್ಠ **4 ANC ತಪಾಸಣೆಗಳನ್ನು** ಪೂರ್ಣಗೊಳಿಸಿ.\n"
            "- ವೈದ್ಯರು/ANM ಸೂಚಿಸಿದಂತೆ **IFA ಮತ್ತು ಕ್ಯಾಲ್ಸಿಯಂ** ಮಾತ್ರೆಗಳನ್ನು ಸೇವಿಸಿ.\n"
            "- ಸೊಪ್ಪು, ಬೇಳೆಕಾಳುಗಳು, ಹಣ್ಣುಗಳು ಮತ್ತು ಶುದ್ಧ ನೀರು ಸೇವಿಸಿ.\n"
            "- **ತುರ್ತು ಎಚ್ಚರಿಕೆ ಚಿಹ್ನೆಗಳು:** ತೀವ್ರ ತಲೆನೋವು, ಮಂಜು ದೃಷ್ಟಿ, ಊತ, ರಕ್ತಸ್ರಾವ ಅಥವಾ ಜ್ವರವಿದ್ದರೆ ತಕ್ಷಣ PHC ಆಸ್ಪತ್ರೆಗೆ ಕರೆದೊಯ್ಯಿರಿ."
        ),
        "ur": (
            "**حاملہ خواتین کی دیکھ بھال اور احتیاطی تدابیر (تعلیمی رہنمائی):**\n"
            "- حمل کا جلد اندراج کروائیں اور کم از کم **4 قبل از پیدائش معائنے (ANC)** مکمل کریں۔\n"
            "- ڈاکٹر یا اے این ایم کی ہدایت کے مطابق **آئرن، فولک ایسڈ (IFA) اور کیلشیم** کی گولیاں باقاعدگی سے لیں۔\n"
            "- ہری سبزیاں، دالیں، پھل اور صاف پانی استعمال کریں اور بلڈ پریشر و ہیموگلوبن کی جانچ کروائیں۔\n"
            "- **فوری خطرے کی علامات:** شدید سر درد، دھندلا نظر آنا، چہرے یا ہاتھوں پر سوجن، خون آنا یا تیز بخار ہو تو فوراً قریبی **PHC یا سرکاری اسپتال** جائیں۔\n\n"
            "*نوٹ: یہ صرف تعلیمی معلومات ہے، علاج کے لیے ڈاکٹر سے رجوع کریں۔*"
        ),
        "te": (
            "**గర్భిణీ సంరక్షణ మరియు జాగ్రత్తలు (ఆరోగ్య విద్యా సమాచారం):**\n"
            "- గర్భధారణను త్వరగా నమోదు చేసి కనీసం **4 ANC పరీక్షలు** పూర్తి చేయండి.\n"
            "- డాక్టర్/ANM సూచించినట్లు **ఐరన్-ఫోలిక్ యాసిడ్ (IFA) మరియు కాల్షియం** మాత్రలు తీసుకోండి.\n"
            "- ఆకుకూరలు, పప్పులు, పండ్లు మరియు శుభ్రమైన నీరు తీసుకోండి.\n"
            "- **అత్యవసర హెచ్చరిక సంకేతాలు:** తీవ్రమైన తలనొప్పి, మసక చూపు, వాపు, రక్తస్రావం లేదా అధిక జ్వరం ఉంటే వెంటనే **PHC లేదా ప్రభుత్వ ఆసుపత్రికి** వెళ్ళండి."
        ),
        "ta": (
            "**கர்ப்பிணி பராமரிப்பு மற்றும் முன்னெச்சரிக்கைகள்:**\n"
            "- கர்ப்பத்தை முன்கூட்டியே பதிவு செய்து குறைந்தது **4 ANC பரிசோதனைகளை** முடிக்கவும்.\n"
            "- மருத்துவர்/ANM ஆலோசனைப்படி **இரும்புச்சத்து-ஃபோலிக் அமிலம் (IFA) மற்றும் கால்சியம்** மாத்திரைகள் எடுத்துக்கொள்ளவும்.\n"
            "- கீரை, பருப்பு, பழங்கள் மற்றும் சுத்தமான குடிநீர் எடுத்துக்கொள்ளவும்.\n"
            "- **அவசர எச்சரிக்கை அறிகுறிகள்:** கடுமையான தலைவலி, மங்கலான பார்வை, வீக்கம், இரத்தப்போக்கு அல்லது அதிக காய்ச்சல் இருந்தால் உடனே **PHC அல்லது அரசு மருத்துவமனைக்கு** செல்லவும்."
        ),
    },
    {
        "keywords": ["vaccin", "immuniz", "newborn", "bcg", "opv", "pentavalent", "ಲಸಿಕೆ", "ನವಜಾತ", "ویکسین", "ٹیکہ", "نوزائیدہ", "టీకా", "నవజాత", "தடுப்பூசி", "குழந்தை"],
        "en": (
            "**Newborn & Child Immunization (Indian UIP Schedule):**\n"
            "- **At Birth:** BCG, OPV-0, Hepatitis B (birth dose).\n"
            "- **6, 10, 14 Weeks:** Pentavalent-1/2/3, OPV-1/2/3, Rotavirus, fIPV.\n"
            "- **9 Months:** MR-1 (Measles-Rubella), Vitamin A.\n"
            "- **16–24 Months:** DPT Booster-1, OPV Booster, MR-2.\n"
            "- Free immunization is provided under India's **Universal Immunization Programme (UIP)** at PHCs and Anganwadis."
        ),
        "kn": (
            "**ನವಜಾತ ಶಿಶು ಮತ್ತು ಮಕ್ಕಳ ಲಸಿಕಾ ವೇಳಾಪಟ್ಟಿ (UIP):**\n"
            "- **ಜನನದ ವೇಳೆ:** BCG, OPV-0, ಹೆಪಟೈಟಿಸ್-ಬಿ.\n"
            "- **6, 10, 14 ವಾರಗಳು:** ಪೆಂಟಾವೇಲೆಂಟ್-1/2/3, OPV-1/2/3, ರೋಟಾವೈರಸ್.\n"
            "- **9 ತಿಂಗಳು:** MR-1 (ದಡಾರ-ರುಬೆಲ್ಲಾ).\n"
            "- **16–24 ತಿಂಗಳು:** DPT ಬೂಸ್ಟರ್-1, MR-2."
        ),
        "ur": (
            "**نوزائیدہ اور بچوں کی ٹیکہ کاری کا شیڈول (بھارتی UIP پروگرام):**\n"
            "- **پیدائش کے وقت:** BCG، OPV-0 اور ہیپاٹائٹس بی۔\n"
            "- **6، 10، 14 ہفتے:** پینٹاویلینٹ 1/2/3، OPV 1/2/3، روٹا وائرس۔\n"
            "- **9 ماہ:** MR-1 (خسرہ اور روبیلا)، وٹامن اے۔\n"
            "- **16 سے 24 ماہ:** DPT بوسٹر-1، MR-2۔\n"
            "- سرکاری PHC اور آنگن واڑی مراکز پر یہ ویکسین مفت لگائی جاتی ہیں۔"
        ),
        "te": (
            "**నవజాత శిశువు మరియు పిల్లల టీకా షెడ్యూల్ (UIP):**\n"
            "- **పుట్టినప్పుడు:** BCG, OPV-0, హెపటైటిస్-బి.\n"
            "- **6, 10, 14 వారాలు:** పెంటావేలెంట్-1/2/3, OPV-1/2/3, రోటావైరస్.\n"
            "- **9 నెలలు:** MR-1, విటమిన్ ఎ.\n"
            "- **16–24 నెలలు:** DPT బూస్టర్-1, MR-2."
        ),
        "ta": (
            "**பிறந்த குழந்தை மற்றும் சிறார் தடுப்பூசி அட்டவணை (UIP):**\n"
            "- **பிறந்தவுடன்:** BCG, OPV-0, ஹெபடைடிஸ்-B.\n"
            "- **6, 10, 14 வாரங்கள்:** பென்டாவேலன்ட்-1/2/3, OPV-1/2/3, ரோட்டாவைரஸ்.\n"
            "- **9 மாதங்கள்:** MR-1, வைட்டமின் A.\n"
            "- **16–24 மாதங்கள்:** DPT பூஸ்டர்-1, MR-2."
        ),
    },
    {
        "keywords": ["warning", "danger", "emergency", "bleed", "bp", "ಅಪಾಯ", "ರಕ್ತಸ್ರಾವ", "خطرہ", "ایمرجنسی", "హెచ్చరిక", "ప్రమాదం", "அபாயம்", "அவசர"],
        "en": "**Urgent Referral Warning Signs:** Maternal BP >= 140/90, severe headache, blurred vision, bleeding, convulsions, or newborn breathing difficulty/inability to feed require immediate referral to the nearest PHC, CHC, or District Hospital.",
        "kn": "**ತುರ್ತು ಅಪಾಯದ ಲಕ್ಷಣಗಳು:** ಅಧಿಕ ರಕ್ತದೊತ್ತಡ (>=140/90), ತೀವ್ರ ತಲೆನೋವು, ರಕ್ತಸ್ರಾವ, ಸೆಳೆತ ಅಥವಾ ನವಜಾತ ಶಿಶುವಿಗೆ ಉಸಿರಾಟದ ತೊಂದರೆಯಾದರೆ ತಕ್ಷಣ PHC/ಜಿಲ್ಲಾ ಆಸ್ಪತ್ರೆಗೆ ಕರೆದೊಯ್ಯಿರಿ.",
        "ur": "**فوری خطرے کی علامات:** بلند فشارِ خون (>=140/90)، شدید سر درد، خون بہنا، دورے پڑنا، یا نوزائیدہ بچے کو سانس لینے یا دودھ پینے میں دشواری ہو تو فوراً قریبی **PHC یا سرکاری اسپتال** لے جائیں۔",
        "te": "**తక్షణ హెచ్చరిక లక్షణాలు:** అధిక BP (>=140/90), తీవ్ర తలనొప్పి, రక్తస్రావం, ఫిట్స్, లేదా నవజాత శిశువుకు శ్వాస ఇబ్బంది ఉంటే వెంటనే సమీప **PHC లేదా ఆసుపత్రికి** తీసుకెళ్ళండి.",
        "ta": "**அவசர எச்சரிக்கை அறிகுறிகள்:** உயர் இரத்த அழுத்தம் (>=140/90), கடுமையான தலைவலி, இரத்தப்போக்கு, வலிப்பு, அல்லது பிறந்த குழந்தைக்கு மூச்சுத்திணறல் இருந்தால் உடனடியாக அருகிலுள்ள **PHC அல்லது அரசு மருத்துவமனைக்கு** அழைத்துச் செல்லவும்.",
    },
    {
        "keywords": ["scheme", "government", "jsy", "janani", "pmsma", "poshan", "ಯೋಜನೆ", "ಸರ್ಕಾರಿ", "اسکیم", "سرکاری", "పథకం", "ప్రభుత్వ", "திட்டம்", "அரசு"],
        "en": "**Official Indian Health Schemes:** Janani Suraksha Yojana (JSY), Janani Shishu Suraksha Karyakram (JSSK), Pradhan Mantri Surakshit Matritva Abhiyan (PMSMA - 9th of every month), Universal Immunization Programme (UIP), and POSHAN Abhiyaan. Verify state-specific eligibility at your PHC.",
        "kn": "**ಪ್ರಮುಖ ಸರ್ಕಾರಿ ಆರೋಗ್ಯ ಯೋಜನೆಗಳು:** ಜನನಿ ಸುರಕ್ಷಾ ಯೋಜನೆ (JSY), JSSK, PMSMA (ತಿಂಗಳ 9ರಂದು ಉಚಿತ ತಪಾಸಣೆ), UIP ಲಸಿಕಾ ಕಾರ್ಯಕ್ರಮ ಮತ್ತು ಪೋಷಣ್ ಅಭಿಯಾನ.",
        "ur": "**اہم سرکاری صحت اسکیمیں:** جننی سرکشا یوجنا (JSY)، جے ایس ایس کے (JSSK مفت زچگی)، پردھان منتری سرکشیت ماترتوا ابھیان (PMSMA ہر ماہ کی 9 تاریخ)، یونیورسل امیونائزیشن پروگرام (UIP) اور پوشن ابھیان۔ مزید معلومات کے لیے اپنے PHC سے رابطہ کریں۔",
        "te": "**ప్రభుత్వ ఆరోగ్య పథకాలు:** జననీ సురక్షా యోజన (JSY), JSSK (ఉచిత ప్రసవం), PMSMA (ప్రతి నెల 9న ఉచిత పరీక్ష), UIP టీకా కార్యక్రమం మరియు పోషణ్ అభియాన్.",
        "ta": "**அரசு சுகாதாரத் திட்டங்கள்:** ஜனனி சுரக்ஷா யோஜனா (JSY), JSSK (இலவச பிரசவம்), PMSMA (மாதம் 9-ஆம் தேதி இலவச பரிசோதனை), UIP தடுப்பூசி திட்டம் மற்றும் போஷன் அபியான்.",
    },
    {
        "keywords": ["nutrition", "diet", "food", "hygiene", "iron", "anemia", "ಪೌಷ್ಟಿಕ", "ಆಹಾರ", "غذا", "آئرن", "పోషణ", "ఆహారం", "ஊட்டச்சத்து", "உணவு"],
        "en": "**Nutrition & Hygiene Guidance:** Eat iron-rich foods (leafy greens, lentils, ragi, jaggery) with vitamin C, wash hands with soap before meals/childcare, and support exclusive breastfeeding for the first 6 months.",
        "kn": "**ಪೌಷ್ಟಿಕಾಂಶ ಮತ್ತು ಸ್ವಚ್ಛತೆ:** ಸೊಪ್ಪು, ರಾಗಿ, ಬೇಳೆಕಾಳು, ಬೆಲ್ಲ ಸೇವಿಸಿ; ಕೈಗಳನ್ನು ಸಾಬೂನಿನಿಂದ ತೊಳೆಯಿರಿ ಮತ್ತು ಮೊದಲ 6 ತಿಂಗಳು ಕೇವಲ ತಾಯಿ ಹಾಲು ನೀಡಿ.",
        "ur": "**غذائیت اور صفائی کی رہنمائی:** ہری سبزیاں، دالیں، راگی اور گڑ وٹامن سی کے ساتھ کھائیں، صابن سے ہاتھ دھوئیں، اور پہلے 6 ماہ صرف ماں کا دودھ پلائیں۔",
        "te": "**పోషణ మరియు పరిశుభ్రత:** ఆకుకూరలు, రాగులు, పప్పులు తినండి; సబ్బుతో చేతులు కడుక్కోండి; మొదటి 6 నెలలు కేవలం తల్లి పాలు మాత్రమే ఇవ్వండి.",
        "ta": "**ஊட்டச்சத்து மற்றும் சுகாதாரம்:** கீரை, ராகி, பருப்பு உணவுகளை உண்ணுங்கள்; சோப்பால் கை கழுவுங்கள்; முதல் 6 மாதங்கள் தாய்ப்பால் மட்டும் கொடுக்கவும்.",
    },
]


def get_gemini_api_key() -> str:
    """Safely read GEMINI_API_KEY from environment variables, Streamlit secrets, or local .env."""
    if "GEMINI_API_KEY" in os.environ:
        env_key = os.environ["GEMINI_API_KEY"].strip()
        return "" if env_key == "your_gemini_api_key_here" else env_key
    try:
        import streamlit as st
        sec_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
        if sec_key and sec_key != "your_gemini_api_key_here":
            return sec_key
    except Exception:
        pass
    try:
        from dotenv import dotenv_values
        env_file = Path(__file__).resolve().parent.parent / ".env"
        if env_file.exists():
            file_key = str(dotenv_values(env_file).get("GEMINI_API_KEY") or "").strip()
            if file_key and file_key != "your_gemini_api_key_here":
                return file_key
    except Exception:
        pass
    return ""


def detect_script_language(text: str, default_language: str = "English") -> str:
    """Detect Kannada, Urdu, Telugu, or Tamil script if present; otherwise keep default."""
    for ch in text or "":
        if "\u0c80" <= ch <= "\u0cff":
            return "Kannada"
        if "\u0600" <= ch <= "\u06ff":
            return "Urdu"
        if "\u0c00" <= ch <= "\u0c7f":
            return "Telugu"
        if "\u0b80" <= ch <= "\u0bff":
            return "Tamil"
    return default_language if default_language in SUPPORTED_LANGUAGES else "English"


def build_location_context(user: dict[str, Any] | None, db_path: str | Path | None = None) -> str:
    """Summarize the user's working location and nearby cached public facilities."""
    if not user:
        return "User location: India (unspecified)."
    loc_parts = [
        p
        for p in [
            user.get("village_locality"),
            user.get("taluk_block"),
            user.get("city_town"),
            user.get("district"),
            user.get("state"),
            user.get("pin_code"),
        ]
        if p
    ]
    phc = user.get("assigned_phc") or "Not specified"
    ctx = f"Working Location: {', '.join(loc_parts) if loc_parts else 'India'}. Assigned PHC: {phc}."
    try:
        with get_connection(db_path) as conn:
            facs = conn.execute(
                "SELECT name, facility_type FROM healthcare_facilities WHERE verified = 1 LIMIT 5"
            ).fetchall()
        if facs:
            ctx += " Cached public facilities: " + "; ".join(f"{r['name']} ({r['facility_type']})" for r in facs)
    except Exception:
        pass
    return ctx


def _rule_based_fallback(
    prompt: str,
    language: str,
    user: dict[str, Any] | None = None,
    db_path: str | Path | None = None,
) -> str:
    """Provide verified 5-language fallback answers when Gemini API is unavailable."""
    effective_lang = language if language in SUPPORTED_LANGUAGES else detect_script_language(prompt, "English")
    lcode = LANG_KEY_MAP.get(effective_lang, "en")
    q = (prompt or "").strip().lower()

    if any(k in q for k in ("location", "phc", "hospital", "village", "district", "where", "ಸ್ಥಳ", "ಆಸ್ಪತ್ರೆ", "ಗ್ರಾಮ", "مقام", "اسپتال", "گاؤں", "స్థానం", "ఆసుపత్రి", "గ్రామం", "இடம்", "மருத்துவமனை", "கிராமம்")):
        loc_ctx = build_location_context(user, db_path=db_path)
        loc_templates = {
            "en": f"**Your Working Area & PHC Context:**\n{loc_ctx}\n\nOpen **Gov Hospital & PHC Locator** in the sidebar to search nearby facilities.",
            "kn": f"**ನಿಮ್ಮ ಕಾರ್ಯಸ್ಥಳ ಮತ್ತು PHC ಮಾಹಿತಿ:**\n{loc_ctx}\n\nಹತ್ತಿರದ ಸರ್ಕಾರಿ ಆಸ್ಪತ್ರೆಗಳನ್ನು ಹುಡುಕಲು **ಸರ್ಕಾರಿ ಆಸ್ಪತ್ರೆ ಮತ್ತು PHC ಶೋಧಕ** ಬಳಸಿ.",
            "ur": f"**آپ کے کام کا علاقہ اور پی ایچ سی کی تفصیل:**\n{loc_ctx}\n\nقریبی سرکاری اسپتال تلاش کرنے کے لیے سائیڈ بار میں **سرکاری اسپتال لوکیٹر** کھولیں۔",
            "te": f"**మీ పని ప్రాంతం & PHC వివరాలు:**\n{loc_ctx}\n\nసమీప ప్రభుత్వ ఆసుపత్రులను కనుగొనడానికి **ప్రభుత్వ ఆసుపత్రి & PHC లొకేటర్** ఉపయోగించండి.",
            "ta": f"**உங்கள் பணிப் பகுதி & PHC விவரம்:**\n{loc_ctx}\n\nஅருகிலுள்ள அரசு மருத்துவமனைகளைக் கண்டறிய **அரசு மருத்துவமனை & PHC தேடல்** பகுதியைத் திறக்கவும்.",
        }
        return loc_templates[lcode]

    for entry in KNOWLEDGE_BASE:
        if any(kw in q for kw in entry["keywords"]):
            return entry.get(lcode) or entry["en"]

    defaults = {
        "en": "**AshaCare AI (Fallback Mode):** Ask about pregnancy care, newborn vaccinations, warning signs, nutrition, government schemes (JSY/PMSMA/UIP), or your assigned PHC.",
        "kn": "**ಆಶಾಕೇರ್ AI (ಆಫ್‌ಲೈನ್ ಮೋಡ್):** ಗರ್ಭಿಣಿ ಆರೈಕೆ, ನವಜಾತ ಶಿಶು ಲಸಿಕೆಗಳು, ಪೌಷ್ಟಿಕಾಂಶ, ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು ಅಥವಾ ನಿಮ್ಮ PHC ಬಗ್ಗೆ ಕೇಳಿ.",
        "ur": "**آشا کیئر اے آئی (آف لائن موڈ):** حمل کی دیکھ بھال، بچوں کی ویکسینیشن، غذائیت، سرکاری اسکیموں یا اپنے PHC کے بارے میں سوال پوچھیں۔",
        "te": "**ఆశాకేర్ AI (ఆఫ్‌లైన్ మోడ్):** గర్భిణీ సంరక్షణ, పిల్లల టీకాలు, పోషణ, ప్రభుత్వ పథకాలు లేదా మీ PHC గురించి అడగండి.",
        "ta": "**ஆஷாகேர் AI (ஆஃப்லைன் முறை):** கர்ப்பிணி பராமரிப்பு, குழந்தை தடுப்பூசிகள், ஊட்டச்சத்து, அரசு திட்டங்கள் அல்லது உங்கள் PHC பற்றி கேளுங்கள்.",
    }
    return defaults[lcode]


def ask_gemini_health_assistant(
    prompt: str,
    language: str = "English",
    history: list[dict[str, str]] | None = None,
    user: dict[str, Any] | None = None,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Query Gemini securely in any of the 5 supported languages with graceful fallback."""
    target_lang = language if language in SUPPORTED_LANGUAGES else detect_script_language(prompt, "English")
    api_key = get_gemini_api_key()
    loc_context = build_location_context(user, db_path=db_path)

    if not api_key:
        return {
            "reply": _rule_based_fallback(prompt, target_lang, user, db_path=db_path),
            "source": "rule_based_fallback",
            "status_note": f"GEMINI_API_KEY not configured; served verified {target_lang} rule-based fallback.",
        }

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

        hist_text = ""
        if history:
            recent = history[-6:]
            hist_text = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in recent)

        full_prompt = (
            f"Requested response language: {target_lang}\n"
            f"ASHA / Staff Context: {loc_context}\n"
            f"{('Recent conversation:\n' + hist_text + '\n') if hist_text else ''}"
            f"User Question: {prompt}"
        )
        response = client.models.generate_content(
            model=model_name,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                system_instruction=MEDICAL_SAFETY_SYSTEM_PROMPT,
                temperature=0.35,
            ),
        )
        text = (getattr(response, "text", "") or "").strip()
        if not text:
            raise ValueError("Empty response from Gemini API.")
        return {
            "reply": text,
            "source": f"gemini ({model_name})",
            "status_note": f"Answered in {target_lang} via Gemini ({model_name}).",
        }
    except Exception as exc:
        err_l = str(exc).lower()
        if "429" in err_l or "quota" in err_l or "resourceexhausted" in err_l:
            note = f"Gemini quota limit reached; served verified {target_lang} fallback."
        elif "api key" in err_l or "401" in err_l or "403" in err_l or "permission" in err_l or "invalid" in err_l:
            note = f"Gemini API key invalid/unauthorized; served verified {target_lang} fallback."
        else:
            note = f"Gemini service unavailable ({type(exc).__name__}); served verified {target_lang} fallback."
        return {
            "reply": _rule_based_fallback(prompt, target_lang, user, db_path=db_path),
            "source": "rule_based_fallback",
            "status_note": note,
        }


def transcribe_audio_with_gemini(
    audio_bytes: bytes,
    language: str = "Kannada",
    mime_type: str = "audio/wav",
) -> tuple[bool, str, str]:
    """Transcribe spoken audio in Kannada, English, Urdu, Telugu, or Tamil using Gemini."""
    api_key = get_gemini_api_key()
    if not api_key:
        return False, "", "GEMINI_API_KEY is not set; use Browser Speech Recognition or text input below."
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        prompt = (
            f"Transcribe this spoken audio accurately in {language} native script "
            "(Kannada, Urdu, Telugu, Tamil, or English). Output ONLY the transcribed words."
        )
        response = client.models.generate_content(
            model=model_name,
            contents=[
                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                prompt,
            ],
        )
        transcript = (getattr(response, "text", "") or "").strip()
        if not transcript:
            return False, "", "No speech detected in audio recording."
        return True, transcript, f"Transcribed ({language}) via Gemini ({model_name})."
    except Exception as exc:
        return False, "", f"Audio transcription unavailable ({type(exc).__name__}); use text input below."

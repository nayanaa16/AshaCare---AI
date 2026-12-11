"""Centralized 5-language translation system for AshaCare AI (English, Kannada, Urdu, Telugu, Tamil)."""

from __future__ import annotations

from typing import Any

SUPPORTED_LANGUAGES = ["English", "Kannada", "Urdu", "Telugu", "Tamil"]

LANGUAGE_DISPLAY: dict[str, str] = {
    "English": "English",
    "Kannada": "ಕನ್ನಡ (Kannada)",
    "Urdu": "اردو (Urdu)",
    "Telugu": "తెలుగు (Telugu)",
    "Tamil": "தமிழ் (Tamil)",
}

SPEECH_LANG_CODES: dict[str, str] = {
    "English": "en-IN",
    "Kannada": "kn-IN",
    "Urdu": "ur-IN",
    "Telugu": "te-IN",
    "Tamil": "ta-IN",
}

NAV_KEYS = [
    "nav_overview",
    "nav_map",
    "nav_hospitals",
    "nav_patients",
    "nav_ai_voice",
    "nav_insights",
    "nav_portal",
]


def is_rtl(language: str | None = None) -> bool:
    """Return True when the active language uses Right-to-Left script (Urdu)."""
    lang = language or get_active_language()
    return lang == "Urdu"


def dir_attr(language: str | None = None) -> str:
    """Return HTML dir attribute value ('rtl' or 'ltr')."""
    return "rtl" if is_rtl(language) else "ltr"


def get_active_language() -> str:
    """Read active UI language from Streamlit session state, defaulting to English."""
    try:
        import streamlit as st
        lang = st.session_state.get("language", "English")
        return lang if lang in SUPPORTED_LANGUAGES else "English"
    except Exception:
        return "English"


TRANSLATIONS: dict[str, dict[str, str]] = {
    # --- Shared / Branding / Language ---
    "app_name": {
        "English": "AshaCare AI",
        "Kannada": "ಆಶಾಕೇರ್ AI",
        "Urdu": "آشا کیئر اے آئی",
        "Telugu": "ఆశాకేర్ AI",
        "Tamil": "ஆஷாகேர் AI",
    },
    "tagline": {
        "English": "Care Beyond Boundaries – Bringing Smart Healthcare to Every Doorstep.",
        "Kannada": "ಗಡಿಗಳಾಚೆಗಿನ ಆರೈಕೆ – ಪ್ರತಿ ಮನೆಬಾಗಿಲಿಗೂ ಸ್ಮಾರ್ಟ್ ಆರೋಗ್ಯ ಸೇವೆ.",
        "Urdu": "سرحدوں سے آگے دیکھ بھال – ہر دہلیز تک اسمارٹ صحت کی سہولت۔",
        "Telugu": "సరిహద్దులకు అతీతమైన సంరక్షణ – ప్రతి ఇంటి గుమ్మానికి స్మార్ట్ ఆరోగ్య సేవ.",
        "Tamil": "எல்லைகள் கடந்த பராமரிப்பு – ஒவ்வொரு வீட்டு வாசலுக்கும் ஸ்மார்ட் மருத்துவ சேவை.",
    },
    "select_language": {
        "English": "App Language",
        "Kannada": "ಆ್ಯಪ್ ಭಾಷೆ",
        "Urdu": "ایپ کی زبان",
        "Telugu": "యాప్ భాష",
        "Tamil": "செயலி மொழி",
    },
    "lang_saved_msg": {
        "English": "Language switched to",
        "Kannada": "ಭಾಷೆಯನ್ನು ಬದಲಾಯಿಸಲಾಗಿದೆ:",
        "Urdu": "زبان تبدیل کر دی گئی ہے:",
        "Telugu": "భాష మార్చబడింది:",
        "Tamil": "மொழி மாற்றப்பட்டது:",
    },
    # --- Roles ---
    "role_asha_worker": {
        "English": "ASHA Worker",
        "Kannada": "ಆಶಾ ಕಾರ್ಯಕರ್ತೆ",
        "Urdu": "آشا ورکر",
        "Telugu": "ఆశా కార్యకర్త",
        "Tamil": "ஆஷா பணியாளர்",
    },
    "role_doctor": {
        "English": "Doctor / Medical Officer",
        "Kannada": "ವೈದ್ಯರು / ವೈದ್ಯಾಧಿಕಾರಿ",
        "Urdu": "ڈاکٹر / میڈیکل آفیسر",
        "Telugu": "డాక్టర్ / మెడికల్ ఆఫీసర్",
        "Tamil": "மருத்துவர் / மருத்துவ அதிகாரி",
    },
    "role_admin": {
        "English": "Administrator",
        "Kannada": "ಆಡಳಿತಾಧಿಕಾರಿ",
        "Urdu": "منتظم (ایڈمن)",
        "Telugu": "అడ్మినిస్ట్రేటర్",
        "Tamil": "நிர்வாகி",
    },
    # --- Landing Page ---
    "hero_badge": {
        "English": "National Smart Community Healthcare Platform",
        "Kannada": "ರಾಷ್ಟ್ರೀಯ ಸ್ಮಾರ್ಟ್ ಸಮುದಾಯ ಆರೋಗ್ಯ ವೇದಿಕೆ",
        "Urdu": "قومی اسمارٹ کمیونٹی ہیلتھ کیئر پلیٹ فارم",
        "Telugu": "జాతీయ స్మార్ట్ కమ్యూనిటీ ఆరోగ్య వేదిక",
        "Tamil": "தேசிய ஸ்மார்ட் சமூக சுகாதார தளம்",
    },
    "hero_headline": {
        "English": "Healthcare That Reaches Every Doorstep.",
        "Kannada": "ಪ್ರತಿ ಮನೆಬಾಗಿಲಿಗೂ ತಲುಪುವ ಆರೋಗ್ಯ ಸೇವೆ.",
        "Urdu": "صحت کی دیکھ بھال جو ہر دہلیز تک پہنچے۔",
        "Telugu": "ప్రతి ఇంటి గుమ్మానికి చేరే ఆరోగ్య సేవ.",
        "Tamil": "ஒவ்வொரு வீட்டு வாசலையும் அடையும் மருத்துவ சேவை.",
    },
    "hero_desc": {
        "English": "An intelligent digital healthcare companion empowering ASHA workers through artificial intelligence, voice technology and connected community healthcare.",
        "Kannada": "ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ, ಧ್ವನಿ ತಂತ್ರಜ್ಞಾನ ಮತ್ತು ಸಂಪರ್ಕಿತ ಸಮುದಾಯ ಆರೋಗ್ಯ ಸೇವೆಯ ಮೂಲಕ ಆಶಾ ಕಾರ್ಯಕರ್ತೆಯರನ್ನು ಸಶಕ್ತಗೊಳಿಸುವ ಡಿಜಿಟಲ್ ಆರೋಗ್ಯ ಸಂಗಾತಿ.",
        "Urdu": "مصنوعی ذہانت، آواز کی ٹیکنالوجی اور مربوط کمیونٹی ہیلتھ کیئر کے ذریعے آشا ورکرز کو بااختیار بنانے والا ایک ذہین ڈیجیٹل ساتھی۔",
        "Telugu": "కృత్రిమ మేధస్సు, వాయిస్ టెక్నాలజీ మరియు అనుసంధానిత కమ్యూనిటీ ఆరోగ్య సేవలతో ఆశా కార్యకర్తలను బలోపేతం చేసే డిజిటల్ ఆరోగ్య సహాయకుడు.",
        "Tamil": "செயற்கை நுண்ணறிவு, குரல் தொழில்நுட்பம் மற்றும் இணைக்கப்பட்ட சமூக நலவாழ்வு மூலம் ஆஷா பணியாளர்களை வலுப்படுத்தும் டிஜிட்டல் துணை.",
    },
    "btn_login": {
        "English": "Login",
        "Kannada": "ಲಾಗಿನ್",
        "Urdu": "لاگ ان",
        "Telugu": "లాగిన్",
        "Tamil": "உள்நுழைக",
    },
    "btn_register": {
        "English": "Register",
        "Kannada": "ನೋಂದಣಿ",
        "Urdu": "رجسٹر کریں",
        "Telugu": "నమోదు",
        "Tamil": "பதிவு செய்க",
    },
    "btn_explore": {
        "English": "Explore Features",
        "Kannada": "ವೈಶಿಷ್ಟ್ಯಗಳನ್ನು ನೋಡಿ",
        "Urdu": "خصوصیات دیکھیں",
        "Telugu": "ఫీచర్లను చూడండి",
        "Tamil": "அம்சங்களைப் பார்க்க",
    },
    "cta_headline": {
        "English": "Empower Healthcare. Connect Communities.",
        "Kannada": "ಆರೋಗ್ಯ ಸೇವೆಯನ್ನು ಸಶಕ್ತಗೊಳಿಸಿ. ಸಮುದಾಯಗಳನ್ನು ಬೆಸೆಯಿರಿ.",
        "Urdu": "صحت کی دیکھ بھال کو بااختیار بنائیں۔ برادریوں کو جوڑیں۔",
        "Telugu": "ఆరోగ్య సేవను శక్తివంతం చేయండి. సమాజాలను కలపండి.",
        "Tamil": "சுகாதாரத்தை வலுப்படுத்துங்கள். சமூகங்களை இணையுங்கள்.",
    },
    "feat_section_title": {
        "English": "Six Pillars of Smart Doorstep Healthcare",
        "Kannada": "ಮನೆಬಾಗಿಲಿನ ಸ್ಮಾರ್ಟ್ ಆರೋಗ್ಯ ಸೇವೆಯ ಆರು ಸ್ತಂಭಗಳು",
        "Urdu": "گھر کی دہلیز پر اسمارٹ ہیلتھ کیئر کے چھ ستون",
        "Telugu": "ఇంటి వద్ద స్మార్ట్ ఆరోగ్య సేవ యొక్క ఆరు స్తంభాలు",
        "Tamil": "வீட்டு வாசல் ஸ்மார்ட் மருத்துவத்தின் ஆறு தூண்கள்",
    },
    "feat_1_title": {"English": "AI Health Assistant", "Kannada": "AI ಆರೋಗ್ಯ ಸಹಾಯಕ", "Urdu": "اے آئی ہیلتھ اسسٹنٹ", "Telugu": "AI ఆరోగ్య సహాయకుడు", "Tamil": "AI மருத்துவ உதவியாளர்"},
    "feat_2_title": {"English": "Smart Patient Management", "Kannada": "ಸ್ಮಾರ್ಟ್ ರೋಗಿ ನಿರ್ವಹಣೆ", "Urdu": "اسمارٹ مریض مینجمنٹ", "Telugu": "స్మార్ట్ రోగి నిర్వహణ", "Tamil": "ஸ்மார்ட் நோயாளி மேலாண்மை"},
    "feat_3_title": {"English": "Maternal and Child Healthcare", "Kannada": "ತಾಯಿ ಮತ್ತು ಮಕ್ಕಳ ಆರೈಕೆ", "Urdu": "زچہ و بچہ کی صحت کی دیکھ بھال", "Telugu": "తల్లి మరియు శిశు ఆరోగ్య సంరక్షణ", "Tamil": "தாய் மற்றும் சேய் நல பராமரிப்பு"},
    "feat_4_title": {"English": "Multilingual Voice Assistant", "Kannada": "ಬಹುಭಾಷಾ ಧ್ವನಿ ಸಹಾಯಕ", "Urdu": "کثیر لسانی وائس اسسٹنٹ", "Telugu": "బహుభాషా వాయిస్ అసిస్టెంట్", "Tamil": "பன்மொழி குரல் உதவியாளர்"},
    "feat_5_title": {"English": "Government Hospital Locator", "Kannada": "ಸರ್ಕಾರಿ ಆಸ್ಪತ್ರೆ ಶೋಧಕ", "Urdu": "سرکاری اسپتال لوکیٹر", "Telugu": "ప్రభుత్వ ఆసుపత్రి లొకేటర్", "Tamil": "அரசு மருத்துவமனை தேடல்"},
    "feat_6_title": {"English": "Smart Vaccination Tracking", "Kannada": "ಸ್ಮಾರ್ಟ್ ಲಸಿಕೆ ಟ್ರ್ಯಾಕಿಂಗ್", "Urdu": "اسمارٹ ویکسینیشن ٹریکنگ", "Telugu": "స్మార్ట్ టీకా ట్రాకింగ్", "Tamil": "ஸ்மார்ட் தடுப்பூசி கண்காணிப்பு"},
    # --- Login & Registration ---
    "welcome_back": {
        "English": "Welcome Back to AshaCare AI",
        "Kannada": "ಆಶಾಕೇರ್ AI ಗೆ ಮತ್ತೆ ಸ್ವಾಗತ",
        "Urdu": "آشا کیئر اے آئی میں خوش آمدید",
        "Telugu": "ఆశాకేర్ AI కి తిరిగి స్వాగతం",
        "Tamil": "ஆஷாகேர் AI-க்கு மீண்டும் வரவேற்கிறோம்",
    },
    "sign_in": {
        "English": "Sign In",
        "Kannada": "ಸೈನ್ ಇನ್ ಮಾಡಿ",
        "Urdu": "سائن ان کریں",
        "Telugu": "సైన్ ఇన్",
        "Tamil": "உள்நுழையவும்",
    },
    "create_account": {
        "English": "Create Account",
        "Kannada": "ಖಾತೆ ತೆರೆಯಿರಿ",
        "Urdu": "اکاؤنٹ بنائیں",
        "Telugu": "ఖాతా సృష్టించండి",
        "Tamil": "கணக்கை உருவாக்கவும்",
    },
    "back_home": {
        "English": "Back to Home",
        "Kannada": "ಮುಖಪುಟಕ್ಕೆ ಹಿಂತಿರುಗಿ",
        "Urdu": "ہوم پر واپس جائیں",
        "Telugu": "హోమ్‌కు తిరిగి వెళ్ళండి",
        "Tamil": "முகப்புக்குத் திரும்பு",
    },
    "login_ident_label": {
        "English": "Mobile Number, Email, or Staff ID",
        "Kannada": "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ, ಇಮೇಲ್ ಅಥವಾ ಸಿಬ್ಬಂದಿ ID",
        "Urdu": "موبائل نمبر، ای میل یا اسٹاف آئی ڈی",
        "Telugu": "మొబైల్ నంబర్, ఇమెయిల్ లేదా స్టాఫ్ ID",
        "Tamil": "மொபைல் எண், மின்னஞ்சல் அல்லது பணியாளர் ID",
    },
    "password_label": {
        "English": "Password",
        "Kannada": "ಪಾಸ್‌ವರ್ಡ್",
        "Urdu": "پاس ورڈ",
        "Telugu": "పాస్‌వర్డ్",
        "Tamil": "கடவுச்சொல்",
    },
    "confirm_password_label": {
        "English": "Confirm Password",
        "Kannada": "ಪಾಸ್‌ವರ್ಡ್ ದೃಢೀಕರಿಸಿ",
        "Urdu": "پاس ورڈ کی تصدیق کریں",
        "Telugu": "పాస్‌వర్డ్ నిర్ధారించండి",
        "Tamil": "கடவுச்சொல்லை உறுதிப்படுத்தவும்",
    },
    "show_password": {
        "English": "Show password",
        "Kannada": "ಪಾಸ್‌ವರ್ಡ್ ತೋರಿಸಿ",
        "Urdu": "پاس ورڈ دکھائیں",
        "Telugu": "పాస్‌వర్డ్ చూపించు",
        "Tamil": "கடவுச்சொல்லைக் காட்டு",
    },
    "remember_me": {
        "English": "Remember me on this device",
        "Kannada": "ಈ ಸಾಧನದಲ್ಲಿ ನನ್ನನ್ನು ನೆನಪಿಡಿ",
        "Urdu": "اس ڈیوائس پر مجھے یاد رکھیں",
        "Telugu": "ఈ పరికరంలో నన్ను గుర్తుంచుకోండి",
        "Tamil": "இந்தச் சாதனத்தில் என்னை நினைவில் வைத்திருங்கள்",
    },
    "forgot_password": {
        "English": "Forgot Password?",
        "Kannada": "ಪಾಸ್‌ವರ್ಡ್ ಮರೆತಿರುವಿರಾ?",
        "Urdu": "پاس ورڈ بھول گئے؟",
        "Telugu": "పాస్‌వర్డ్ మర్చిపోయారా?",
        "Tamil": "கடவுச்சொல்லை மறந்துவிட்டீர்களா?",
    },
    "demo_accounts_title": {
        "English": "Hackathon Demo Accounts (Synthetic)",
        "Kannada": "ಹ್ಯಾಕಥಾನ್ ಡೆಮೊ ಖಾತೆಗಳು (ಪ್ರಾಯೋಗಿಕ)",
        "Urdu": "ہیکاتھون ڈیمو اکاؤنٹس",
        "Telugu": "హ్యాకథాన్ డెమో ఖాతాలు",
        "Tamil": "ஹேக்கத்தான் டெமோ கணக்குகள்",
    },
    "full_name_label": {
        "English": "Full Name *",
        "Kannada": "ಪೂರ್ಣ ಹೆಸರು *",
        "Urdu": "پورا نام *",
        "Telugu": "పూర్తి పేరు *",
        "Tamil": "முழுப் பெயர் *",
    },
    "mobile_label": {
        "English": "Mobile Number *",
        "Kannada": "ಮೊಬೈಲ್ ಸಂಖ್ಯೆ *",
        "Urdu": "موبائل نمبر *",
        "Telugu": "మొబైల్ నంబర్ *",
        "Tamil": "மொபைல் எண் *",
    },
    "email_label": {
        "English": "Email Address (Optional)",
        "Kannada": "ಇಮೇಲ್ ವಿಳಾಸ (ಐಚ್ಛಿಕ)",
        "Urdu": "ای میل ایڈریس (اختیاری)",
        "Telugu": "ఇమెయిల్ చిరునామా (ఐచ్ఛికం)",
        "Tamil": "மின்னஞ்சல் முகவரி (விருப்பம்)",
    },
    "role_label": {
        "English": "Role *",
        "Kannada": "ಪಾತ್ರ *",
        "Urdu": "کردار *",
        "Telugu": "పాత్ర *",
        "Tamil": "பங்கு *",
    },
    "preferred_lang_label": {
        "English": "Preferred Language *",
        "Kannada": "ಆದ್ಯತೆಯ ಭಾಷೆ *",
        "Urdu": "ترجیحی زبان *",
        "Telugu": "ప్రాధాన్య భాష *",
        "Tamil": "விருப்பமான மொழி *",
    },
    # --- Sidebar Navigation ---
    "workspace_modules": {
        "English": "Workspace Modules",
        "Kannada": "ಕಾರ್ಯಕ್ಷೇತ್ರ ವಿಭಾಗಗಳು",
        "Urdu": "ورک اسپیس ماڈیولز",
        "Telugu": "వర్క్‌స్పేస్ మాడ్యూల్స్",
        "Tamil": "பணியிடப் பகுதிகள்",
    },
    "nav_overview": {
        "English": "Workspace Overview",
        "Kannada": "ಕಾರ್ಯಕ್ಷೇತ್ರ ಅವಲೋಕನ",
        "Urdu": "ورک اسپیس کا جائزہ",
        "Telugu": "వర్క్‌స్పేస్ అవలోకనం",
        "Tamil": "பணியிட கண்ணோட்டம்",
    },
    "nav_map": {
        "English": "India Location & Map",
        "Kannada": "ಭಾರತ ಸ್ಥಳ ಮತ್ತು ನಕ್ಷೆ",
        "Urdu": "بھارت کا مقام اور نقشہ",
        "Telugu": "భారతదేశ స్థానం & మ్యాప్",
        "Tamil": "இந்தியா இடம் & வரைபடம்",
    },
    "nav_hospitals": {
        "English": "Gov Hospital & PHC Locator",
        "Kannada": "ಸರ್ಕಾರಿ ಆಸ್ಪತ್ರೆ ಮತ್ತು PHC ಶೋಧಕ",
        "Urdu": "سرکاری اسپتال اور پی ایچ سی لوکیٹر",
        "Telugu": "ప్రభుత్వ ఆసుపత్రి & PHC లొకేటర్",
        "Tamil": "அரசு மருத்துவமனை & PHC தேடல்",
    },
    "nav_patients": {
        "English": "Patients, Maternal & Child",
        "Kannada": "ರೋಗಿಗಳು, ತಾಯಿ ಮತ್ತು ಮಕ್ಕಳು",
        "Urdu": "مریض، زچہ و بچہ کی صحت",
        "Telugu": "రోగులు, తల్లి & శిశు ఆరోగ్యం",
        "Tamil": "நோயாளிகள், தாய் & சேய் நலம்",
    },
    "nav_ai_voice": {
        "English": "Multilingual Voice & Gemini AI",
        "Kannada": "ಬಹುಭಾಷಾ ಧ್ವನಿ ಮತ್ತು ಜೆಮಿನಿ AI",
        "Urdu": "کثیر لسانی آواز اور جیمینی اے آئی",
        "Telugu": "బహుభాషా వాయిస్ & జెమిని AI",
        "Tamil": "பன்மொழி குரல் & ஜெமினி AI",
    },
    "nav_insights": {
        "English": "Smart Insights & Reports",
        "Kannada": "ಸ್ಮಾರ್ಟ್ ಒಳನೋಟಗಳು ಮತ್ತು ವರದಿಗಳು",
        "Urdu": "اسمارٹ بصیرت اور رپورٹس",
        "Telugu": "స్మార్ట్ అంతర్దృష్టులు & నివేదికలు",
        "Tamil": "ஸ்மார்ட் நுண்ணறிவு & அறிக்கைகள்",
    },
    "nav_portal": {
        "English": "Doctor & Admin Portal",
        "Kannada": "ವೈದ್ಯರು ಮತ್ತು ಆಡಳಿತ ಪೋರ್ಟಲ್",
        "Urdu": "ڈاکٹر اور ایڈمن پورٹل",
        "Telugu": "డాక్టర్ & అడ్మిన్ పోర్టల్",
        "Tamil": "மருத்துவர் & நிர்வாகி தளம்",
    },
    "public_home_btn": {
        "English": "Public Home",
        "Kannada": "ಸಾರ್ವಜನಿಕ ಮುಖಪುಟ",
        "Urdu": "پبلک ہوم",
        "Telugu": "పబ్లిక్ హోమ్",
        "Tamil": "பொது முகப்பு",
    },
    "sign_out_btn": {
        "English": "Sign Out",
        "Kannada": "ಸೈನ್ ಔಟ್",
        "Urdu": "سائن آؤٹ",
        "Telugu": "సైన్ అవుట్",
        "Tamil": "வெளியேறு",
    },
    "auth_required_warn": {
        "English": "Please sign in to access the protected AshaCare AI workspace.",
        "Kannada": "ರಕ್ಷಿತ ಆಶಾಕೇರ್ AI ಕಾರ್ಯಕ್ಷೇತ್ರವನ್ನು ಪ್ರವೇಶಿಸಲು ದಯವಿಟ್ಟು ಸೈನ್ ಇನ್ ಮಾಡಿ.",
        "Urdu": "محفوظ آشا کیئر اے آئی ورک اسپیس تک رسائی کے لیے براہ کرم سائن ان کریں۔",
        "Telugu": "రక్షిత ఆశాకేర్ AI వర్క్‌స్పేస్‌ను యాక్సెస్ చేయడానికి దయచేసి సైన్ ఇన్ చేయండి.",
        "Tamil": "பாதுகாக்கப்பட்ட ஆஷாகேர் AI பணியிடத்தை அணுக உள்நுழையவும்.",
    },
    # --- Dashboard ---
    "dash_greeting": {
        "English": "Namaskara",
        "Kannada": "ನಮಸ್ಕಾರ",
        "Urdu": "آداب / نمستے",
        "Telugu": "నమస్కారం",
        "Tamil": "வணக்கம்",
    },
    "kpi_beneficiaries": {
        "English": "Beneficiaries",
        "Kannada": "ಫಲಾನುಭವಿಗಳು",
        "Urdu": "مستفید افراد",
        "Telugu": "లబ్ధిదారులు",
        "Tamil": "பயனாளிகள்",
    },
    "kpi_pregnant": {
        "English": "Pregnant Women",
        "Kannada": "ಗರ್ಭಿಣಿಯರು",
        "Urdu": "حاملہ خواتین",
        "Telugu": "గర్భిణీలు",
        "Tamil": "கர்ப்பிணிப் பெண்கள்",
    },
    "kpi_newborns": {
        "English": "Newborns",
        "Kannada": "ನವಜಾತ ಶಿಶುಗಳು",
        "Urdu": "نوزائیدہ بچے",
        "Telugu": "నవజాత శిశువులు",
        "Tamil": "பிறந்த குழந்தைகள்",
    },
    "kpi_pending_fu": {
        "English": "Pending Follow-ups",
        "Kannada": "ಬಾಕಿ ಇರುವ ಭೇಟಿಗಳು",
        "Urdu": "زیر التواء فالو اپس",
        "Telugu": "పెండింగ్ ఫాలో-అప్స్",
        "Tamil": "நிலுவை பின்தொடர்தல்",
    },
    "kpi_completed_visits": {
        "English": "Completed Visits",
        "Kannada": "ಪೂರ್ಣಗೊಂಡ ಭೇಟಿಗಳು",
        "Urdu": "مکمل شدہ دورے",
        "Telugu": "పూర్తయిన సందర్శనలు",
        "Tamil": "நிறைவடைந்த வருகைகள்",
    },
    "notifications_title": {
        "English": "Important Notifications & Alerts",
        "Kannada": "ಪ್ರಮುಖ ಸೂಚನೆಗಳು ಮತ್ತು ಎಚ್ಚರಿಕೆಗಳು",
        "Urdu": "اہم اطلاعات اور الرٹس",
        "Telugu": "ముఖ్యమైన నోటిఫికేషన్లు & హెచ్చరికలు",
        "Tamil": "முக்கிய அறிவிப்புகள் & எச்சரிக்கைகள்",
    },
    "followups_title": {
        "English": "Upcoming & Overdue Follow-ups",
        "Kannada": "ಮುಂಬರುವ ಮತ್ತು ವಿಳಂಬಿತ ಭೇಟಿಗಳು",
        "Urdu": "آنے والے اور تاخیر شدہ فالو اپس",
        "Telugu": "రాబోయే & ఆలస్యమైన ఫాలో-అప్స్",
        "Tamil": "வரவிருக்கும் & தாமதமான பின்தொடர்தல்கள்",
    },
    "quick_actions": {
        "English": "Quick Workspace Actions",
        "Kannada": "ತ್ವರಿತ ಕಾರ್ಯಗಳು",
        "Urdu": "فوری اقدامات",
        "Telugu": "త్వరిత చర్యలు",
        "Tamil": "விரைவு செயல்கள்",
    },
    "recent_visits": {
        "English": "Recent Completed Visits",
        "Kannada": "ಇತ್ತೀಚಿನ ಪೂರ್ಣಗೊಂಡ ಭೇಟಿಗಳು",
        "Urdu": "حالیہ مکمل شدہ دورے",
        "Telugu": "ఇటీవల పూర్తయిన సందర్శనలు",
        "Tamil": "சமீபத்திய நிறைவடைந்த வருகைகள்",
    },
    "edit_location_profile": {
        "English": "Edit My Working Location Profile",
        "Kannada": "ನನ್ನ ಕಾರ್ಯಸ್ಥಳ ಪ್ರೊಫೈಲ್ ಸಂಪಾದಿಸಿ",
        "Urdu": "میرا ورکنگ لوکیشن پروفائل تبدیل کریں",
        "Telugu": "నా పని స్థల ప్రొఫైల్‌ను సవరించండి",
        "Tamil": "எனது பணி இட சுயவிவரத்தைத் திருத்து",
    },
    "mark_read": {
        "English": "Mark Read",
        "Kannada": "ಓದಲಾಗಿದೆ",
        "Urdu": "پڑھا ہوا نشان زد کریں",
        "Telugu": "చదివినట్లు గుర్తించు",
        "Tamil": "படித்ததாகக் குறி",
    },
    # --- Location / Map / Hospitals ---
    "state_label": {
        "English": "State / Union Territory",
        "Kannada": "ರಾಜ್ಯ / ಕೇಂದ್ರಾಡಳಿತ ಪ್ರದೇಶ",
        "Urdu": "ریاست / مرکز کے زیر انتظام علاقہ",
        "Telugu": "రాష్ట్రం / కేంద్రపాలిత ప్రాంతం",
        "Tamil": "மாநிலம் / யூனியன் பிரதேசம்",
    },
    "district_label": {
        "English": "District",
        "Kannada": "ಜಿಲ್ಲೆ",
        "Urdu": "ضلع",
        "Telugu": "జిల్లా",
        "Tamil": "மாவட்டம்",
    },
    "city_label": {
        "English": "City / Town",
        "Kannada": "ನಗರ / ಪಟ್ಟಣ",
        "Urdu": "شہر / قصبہ",
        "Telugu": "నగరం / పట్టణం",
        "Tamil": "நகரம் / பேரூராட்சி",
    },
    "taluk_label": {
        "English": "Taluk / Tehsil / Block",
        "Kannada": "ತಾಲೂಕು / ಬ್ಲಾಕ್",
        "Urdu": "تعلقہ / تحصیل / بلاک",
        "Telugu": "తాలూకా / మండలం / బ్లాక్",
        "Tamil": "வட்டம் / தாலுகா / தொகுதி",
    },
    "village_label": {
        "English": "Village / Locality",
        "Kannada": "ಗ್ರಾಮ / ಬಡಾವಣೆ",
        "Urdu": "گاؤں / محلہ",
        "Telugu": "గ్రామం / ప్రాంతం",
        "Tamil": "கிராமம் / பகுதி",
    },
    "pin_label": {
        "English": "PIN Code (Optional)",
        "Kannada": "ಪಿನ್ ಕೋಡ್ (ಐಚ್ಛಿಕ)",
        "Urdu": "پن کوڈ (اختیاری)",
        "Telugu": "పిన్ కోడ్ (ఐచ్ఛికం)",
        "Tamil": "அஞ்சல் குறியீடு (விருப்பம்)",
    },
    "phc_label": {
        "English": "Assigned PHC / Facility",
        "Kannada": "ನಿಯೋಜಿತ PHC / ಆರೋಗ್ಯ ಕೇಂದ್ರ",
        "Urdu": "تفویض شدہ پی ایچ سی / مرکز",
        "Telugu": "కేటాయించిన PHC / ఆరోగ్య కేంద్రం",
        "Tamil": "ஒதுக்கப்பட்ட PHC / சுகாதார நிலையம்",
    },
    "find_hospitals_btn": {
        "English": "Find Government Hospitals Near Me",
        "Kannada": "ನನ್ನ ಹತ್ತಿರದ ಸರ್ಕಾರಿ ಆಸ್ಪತ್ರೆಗಳನ್ನು ಹುಡುಕಿ",
        "Urdu": "میرے قریب سرکاری اسپتال تلاش کریں",
        "Telugu": "నా సమీపంలోని ప్రభుత్వ ఆసుపత్రులను కనుగొనండి",
        "Tamil": "எனக்கு அருகிலுள்ள அரசு மருத்துவமனைகளைக் கண்டறி",
    },
    # --- Patients, Maternal, Child, AI, Reports ---
    "patients_title": {
        "English": "Patients, Maternal & Child Health Tracking",
        "Kannada": "ರೋಗಿಗಳು, ತಾಯಿ ಮತ್ತು ಮಕ್ಕಳ ಆರೋಗ್ಯ ಟ್ರ್ಯಾಕಿಂಗ್",
        "Urdu": "مریضوں، زچہ و بچہ کی صحت کی نگرانی",
        "Telugu": "రోగులు, తల్లి & శిశు ఆరోగ్య ట్రాకింగ్",
        "Tamil": "நோயாளிகள், தாய் & சேய் நலக் கண்காணிப்பு",
    },
    "ai_voice_title": {
        "English": "Multilingual AI Health & Voice Assistant",
        "Kannada": "ಬಹುಭಾಷಾ AI ಆರೋಗ್ಯ ಮತ್ತು ಧ್ವನಿ ಸಹಾಯಕ",
        "Urdu": "کثیر لسانی اے آئی ہیلتھ اور وائس اسسٹنٹ",
        "Telugu": "బహుభాషా AI ఆరోగ్య & వాయిస్ అసిస్టెంట్",
        "Tamil": "பன்மொழி AI மருத்துவ & குரல் உதவியாளர்",
    },
    "insights_title": {
        "English": "Smart Insights, Charts & Report Generator",
        "Kannada": "ಸ್ಮಾರ್ಟ್ ಒಳನೋಟಗಳು, ಚಾರ್ಟ್‌ಗಳು ಮತ್ತು ವರದಿ ತಯಾರಕ",
        "Urdu": "اسمارٹ بصیرت، چارٹس اور رپورٹ جنریٹر",
        "Telugu": "స్మార్ట్ అంతర్దృష్టులు, చార్ట్‌లు & నివేదికల తయారీ",
        "Tamil": "ஸ்மார்ட் நுண்ணறிவு, வரைபடங்கள் & அறிக்கை உருவாக்கி",
    },
    "portal_title": {
        "English": "Doctor & Administrator Management Portal",
        "Kannada": "ವೈದ್ಯರು ಮತ್ತು ಆಡಳಿತ ನಿರ್ವಹಣಾ ಪೋರ್ಟಲ್",
        "Urdu": "ڈاکٹر اور منتظم مینجمنٹ پورٹل",
        "Telugu": "డాక్టర్ & అడ్మిన్ నిర్వహణ పోర్టల్",
        "Tamil": "மருத்துவர் & நிர்வாக மேலாண்மை தளம்",
    },
    "tab_patients": {"English": "Patients & Registration", "Kannada": "ರೋಗಿಗಳು ಮತ್ತು ನೋಂದಣಿ", "Urdu": "مریض اور رجسٹریشن", "Telugu": "రోగులు & నమోదు", "Tamil": "நோயாளிகள் & பதிவு"},
    "tab_maternal": {"English": "Maternal Health (ANC/PNC)", "Kannada": "ತಾಯಿ ಆರೋಗ್ಯ (ANC/PNC)", "Urdu": "زچہ کی صحت (ANC/PNC)", "Telugu": "తల్లి ఆరోగ్యం (ANC/PNC)", "Tamil": "தாய் நலம் (ANC/PNC)"},
    "tab_child": {"English": "Newborn & Child Health", "Kannada": "ನವಜಾತ ಮತ್ತು ಮಕ್ಕಳ ಆರೋಗ್ಯ", "Urdu": "نوزائیدہ اور بچے کی صحت", "Telugu": "నవజాత & శిశు ఆరోగ్యం", "Tamil": "பிறந்த குழந்தை & சிறார் நலம்"},
    "tab_vaccines": {"English": "Immunization Schedule", "Kannada": "ಲಸಿಕಾ ವೇಳಾಪಟ್ಟಿ", "Urdu": "ٹیکہ کاری کا شیڈول", "Telugu": "టీకా షెడ్యూల్", "Tamil": "தடுப்பூசி அட்டவணை"},
    "tab_followups": {"English": "Follow-ups & Reminders", "Kannada": "ಫಾಲೋ-ಅಪ್ ಮತ್ತು ಜ್ಞಾಪನೆಗಳು", "Urdu": "فالو اپس اور یاد دہانیاں", "Telugu": "ఫాలో-అప్స్ & రిమైండర్లు", "Tamil": "பின்தொடர்தல் & நினைவூட்டல்கள்"},
    "tab_analytics": {"English": "Interactive Analytics", "Kannada": "ಸಂವಾದಾತ್ಮಕ ವಿಶ್ಲೇಷಣೆ", "Urdu": "انٹرایکٹو تجزیات", "Telugu": "ఇంటరాక్టివ్ అనలిటిక్స్", "Tamil": "பகுப்பாய்வு வரைபடங்கள்"},
    "tab_insights": {"English": "Explainable Smart Insights", "Kannada": "ವಿವರಣಾತ್ಮಕ ಸ್ಮಾರ್ಟ್ ಒಳನೋಟಗಳು", "Urdu": "وضاحتی اسمارٹ بصیرت", "Telugu": "వివరణాత్మక స్మార్ట్ అంతర్దృష్టులు", "Tamil": "விளக்கமான ஸ்மார்ட் நுண்ணறிவு"},
    "tab_reports": {"English": "PDF & CSV Reports", "Kannada": "PDF ಮತ್ತು CSV ವರದಿಗಳು", "Urdu": "پی ڈی ایف اور سی ایس وی رپورٹس", "Telugu": "PDF & CSV నివేదికలు", "Tamil": "PDF & CSV அறிக்கைகள்"},
    "tab_voice": {"English": "Multilingual Voice Assistant", "Kannada": "ಬಹುಭಾಷಾ ಧ್ವನಿ ಸಹಾಯಕ", "Urdu": "کثیر لسانی وائس اسسٹنٹ", "Telugu": "బహుభాషా వాయిస్ అసిస్టెంట్", "Tamil": "பன்மொழி குரல் உதவியாளர்"},
    "tab_chat": {"English": "AI Health Education Chat", "Kannada": "AI ಆರೋಗ್ಯ ಶಿಕ್ಷಣ ಚಾಟ್", "Urdu": "اے آئی ہیلتھ ایجوکیشن چیٹ", "Telugu": "AI ఆరోగ్య విద్యా చాట్", "Tamil": "AI சுகாதார கல்வி அரட்டை"},
}

NAV_ICONS: dict[str, str] = {
    "nav_overview": "🏠",
    "nav_map": "🗺️",
    "nav_hospitals": "🏥",
    "nav_patients": "👩‍⚕️",
    "nav_ai_voice": "🎙️",
    "nav_insights": "📊",
    "nav_portal": "🛡️",
}


def t(key: str, language: str | None = None) -> str:
    """Translate a centralized key into the active or specified language."""
    lang = language if language in SUPPORTED_LANGUAGES else get_active_language()
    entry = TRANSLATIONS.get(key)
    if not entry:
        return key
    return entry.get(lang) or entry.get("English") or key


def nav_label(nav_key: str, language: str | None = None) -> str:
    """Return icon + translated label for a sidebar navigation key."""
    icon = NAV_ICONS.get(nav_key, "•")
    return f"{icon} {t(nav_key, language)}"


def role_label(role_key: str, language: str | None = None) -> str:
    """Return translated human-readable label for a role key."""
    mapping = {
        "asha_worker": "role_asha_worker",
        "doctor": "role_doctor",
        "admin": "role_admin",
    }
    return t(mapping.get(role_key, role_key), language)


def render_rtl_markdown(html_or_text: str, language: str | None = None) -> str:
    """Wrap text/HTML in an RTL container when Urdu is active."""
    if is_rtl(language):
        return f'<div dir="rtl" class="rtl-content">{html_or_text}</div>'
    return html_or_text

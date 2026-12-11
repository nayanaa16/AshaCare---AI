"""5-Language Voice Assistant intent router & honest Web Speech STT/TTS widget."""

from __future__ import annotations

import json
import re

NAV_KEYWORDS = {
    "hospital": "nav_hospitals",
    "phc": "nav_hospitals",
    "chc": "nav_hospitals",
    "ಆಸ್ಪತ್ರೆ": "nav_hospitals",
    "اسپتال": "nav_hospitals",
    "ఆసుపత్రి": "nav_hospitals",
    "மருத்துவமனை": "nav_hospitals",
    "map": "nav_map",
    "location": "nav_map",
    "village": "nav_map",
    "ನಕ್ಷೆ": "nav_map",
    "نقشہ": "nav_map",
    "మ్యాప్": "nav_map",
    "வரைபடம்": "nav_map",
    "patient": "nav_patients",
    "maternal": "nav_patients",
    "child": "nav_patients",
    "vaccination": "nav_patients",
    "ರೋಗಿ": "nav_patients",
    "مریض": "nav_patients",
    "రోగి": "nav_patients",
    "நோயாளி": "nav_patients",
    "dashboard": "nav_overview",
    "home": "nav_overview",
    "ಡ್ಯಾಶ್": "nav_overview",
    "report": "nav_insights",
    "insight": "nav_insights",
    "ವರದಿ": "nav_insights",
    "رپورٹ": "nav_insights",
    "నివేదిక": "nav_insights",
    "அறிக்கை": "nav_insights",
}


def detect_voice_intent(text: str) -> tuple[str, str]:
    """Detect voice intent across English, Kannada, Urdu, Telugu, and Tamil."""
    raw = (text or "").strip()
    low = raw.lower()

    if any(
        p in low
        for p in (
            "register patient",
            "new patient",
            "add patient",
            "ಹೊಸ ರೋಗಿ",
            "ನೋಂದಾಯಿಸ",
            "نیا مریض",
            "رجسٹر",
            "కొత్త రోగి",
            "నమోదు",
            "புதிய நோயாளி",
            "பதிவு",
        )
    ):
        return "register_patient", raw

    if any(
        p in low
        for p in (
            "search patient",
            "find patient",
            "look up",
            "ರೋಗಿ ಹುಡುಕಿ",
            "ಹುಡುಕಿ",
            "مریض تلاش",
            "تلاش",
            "రోగిని వెతకండి",
            "వెతకండి",
            "நோயாளி தேடு",
            "தேடு",
        )
    ):
        cleaned = re.sub(
            r"(?i)(search patient|find patient|look up|ರೋಗಿ ಹುಡುಕಿ|ಹುಡುಕಿ|مریض تلاش|تلاش|రోగిని వెతకండి|వెతకండి|நோயாளி தேடு|தேடு)",
            "",
            raw,
        ).strip()
        return "search_patient", cleaned or raw

    if any(p in low for p in ("follow up", "follow-up", "visit note", "ಫಾಲೋ", "ಭೇಟಿ ದಾಖಲಿಸಿ", "فالو اپ", "ఫాలో అప్", "பின்தொடர்தல்")):
        return "log_followup", raw

    if any(p in low for p in ("open ", "go to ", "navigate ", "show ", "ತೆರೆಯಿರಿ", "کھولیں", "తెరవండి", "திற")):
        for kw, target_key in NAV_KEYWORDS.items():
            if kw in low:
                return "navigate", target_key

    return "health_query", raw


def build_web_speech_widget_html(
    lang_code: str = "kn-IN",
    text_to_speak: str = "",
    auto_speak: bool = False,
) -> str:
    """Build honest browser Web Speech API (STT + TTS) component supporting 5 Indian languages."""
    safe_tts = json.dumps(text_to_speak or "", ensure_ascii=False)
    safe_lang = json.dumps(lang_code)
    auto_js = "true" if auto_speak and text_to_speak else "false"
    rtl_style = "direction:rtl;text-align:right;" if lang_code.startswith("ur") else ""

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8"/>
        <style>
            body {{ margin:0; padding:0; font-family: 'Plus Jakarta Sans', system-ui, sans-serif; }}
            .voice-box {{
                background: linear-gradient(135deg, #14243A 0%, #1F395C 100%);
                color: #FFFFFF;
                border-radius: 16px;
                padding: 15px 18px;
                border: 1px solid rgba(99,199,192,0.4);
                {rtl_style}
            }}
            .btn-row {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; }}
            button {{
                border:none; border-radius:12px; padding:9px 14px;
                font-weight:700; cursor:pointer; font-size:13px;
            }}
            #btn-mic {{ background: linear-gradient(135deg, #F2A541, #F07870); color:#fff; }}
            #btn-speak {{ background: #63C7C0; color:#14243A; }}
            #btn-stop {{ background: rgba(255,255,255,0.16); color:#fff; }}
            #btn-copy {{ background: rgba(242,165,65,0.25); color:#FFE0AE; border:1px solid #F2A541; }}
            #status {{ margin-top:10px; font-size:12.5px; color:#9FF2EC; }}
            #transcript {{
                margin-top:8px; width:100%; box-sizing:border-box; border-radius:10px;
                padding:8px 10px; border:1px solid rgba(255,255,255,0.22);
                background:rgba(255,255,255,0.08); color:#fff; font-size:13.5px;
                {rtl_style}
            }}
        </style>
    </head>
    <body>
        <div class="voice-box">
            <div class="btn-row">
                <button id="btn-mic" onclick="startListening()">🎙️ Speak Now ({lang_code})</button>
                <button id="btn-speak" onclick="speakResponse()">🔊 Replay Response</button>
                <button id="btn-stop" onclick="stopAll()">⏹️ Stop Audio</button>
                <button id="btn-copy" onclick="copyTranscript()">📋 Copy Recognized Text</button>
            </div>
            <div id="status">Ready. Click 'Speak Now' for browser Speech-to-Text ({lang_code}), or use the Mic Recorder / Text fallback below.</div>
            <input id="transcript" type="text" placeholder="Captured speech transcript will appear here only when detected..." readonly/>
        </div>
        <script>
            const ttsText = {safe_tts};
            const langCode = {safe_lang};
            let recognition = null;
            let gotFinalTranscript = false;

            function speakResponse() {{
                if (!('speechSynthesis' in window)) {{
                    document.getElementById('status').innerText = "Browser Text-to-Speech is not supported here. Read the text response below.";
                    return;
                }}
                window.speechSynthesis.cancel();
                if (!ttsText) {{
                    document.getElementById('status').innerText = "Ask a question first to hear the spoken response.";
                    return;
                }}
                const utter = new SpeechSynthesisUtterance(ttsText.replace(/[*#_`]/g, ''));
                utter.lang = langCode;
                utter.rate = 0.95;
                window.speechSynthesis.speak(utter);
                document.getElementById('status').innerText = "🔊 Playing speech synthesis (" + langCode + ")...";
            }}

            function stopAll() {{
                if ('speechSynthesis' in window) window.speechSynthesis.cancel();
                if (recognition) {{
                    try {{ recognition.stop(); }} catch(e) {{}}
                }}
                document.getElementById('status').innerText = "⏹️ Audio / Microphone stopped.";
            }}

            function copyTranscript() {{
                const val = document.getElementById('transcript').value;
                if (val && navigator.clipboard) {{
                    navigator.clipboard.writeText(val);
                    document.getElementById('status').innerText = "Copied! Paste into the Voice Command box below and press Send.";
                }} else {{
                    document.getElementById('status').innerText = "No recognized speech text to copy yet.";
                }}
            }}

            function startListening() {{
                const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
                if (!SR) {{
                    document.getElementById('status').innerText =
                        "Browser SpeechRecognition unavailable for this browser. Use the Streamlit Audio Recorder or Text Input below.";
                    return;
                }}
                gotFinalTranscript = false;
                recognition = new SR();
                recognition.lang = langCode;
                recognition.interimResults = true;
                recognition.maxAlternatives = 1;
                document.getElementById('status').innerText = "🎙️ Microphone active (" + langCode + ") — speak clearly...";
                recognition.onresult = function(event) {{
                    let text = "";
                    for (let i = 0; i < event.results.length; i++) {{
                        text += event.results[i][0].transcript;
                    }}
                    if (text.trim()) gotFinalTranscript = true;
                    document.getElementById('transcript').value = text;
                }};
                recognition.onerror = function(e) {{
                    document.getElementById('status').innerText =
                        "Speech recognition failed (" + e.error + ") for " + langCode + ". Use text fallback below.";
                }};
                recognition.onend = function() {{
                    if (gotFinalTranscript) {{
                        document.getElementById('status').innerText = "✅ Speech captured. Copy and paste below or use Streamlit Audio Recorder.";
                    }} else {{
                        document.getElementById('status').innerText =
                            "⚠️ No speech captured or language not supported by browser mic (" + langCode + "). Use text fallback below.";
                    }}
                }};
                recognition.start();
            }}

            if ({auto_js}) {{
                setTimeout(speakResponse, 250);
            }}
        </script>
    </body>
    </html>
    """

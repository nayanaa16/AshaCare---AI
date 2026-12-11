# AshaCare AI – Connected India Smart Community Healthcare

**Tagline:** *Care Beyond Boundaries – Bringing Smart Healthcare to Every Doorstep.*

## Project Structure
- `app.py` — Main Streamlit entry point & role-based workspace router
- `authentication/auth.py` — PBKDF2-HMAC-SHA256 hashing, validation, HMAC session persistence, role guards
- `database/db.py` & `database/seed_data.py` — Normalized 20-table SQLite schema & idempotent synthetic demo data
- `modules/` — Landing page, Login/Registration, Workspace Overview, India & Village Map, Hospital Locator, Patient/Maternal/Child/Vaccination/Follow-ups, AI & Kannada Voice Assistant, Smart Insights & Reports, Doctor & Admin Portal
- `services/` — India locations, Nominatim geocoding, Leaflet map builder, Overpass hospital locator, Patient/Maternal/Child/Sync services, Gemini AI & Voice intent services, Explainable Insights, Branded PDF/CSV exports
- `assets/` — Custom theme CSS (`styles.css`) and AshaCare AI visual assets (`images/`)
- `tests/` — Phase 2 through Phase 7 automated test suites (`test_phase2.py` – `test_phase7.py`)

## Running in Antigravity IDE or VS Code

### 1. Configure Environment Variables (Optional for Live Gemini AI)
```powershell
copy .env.example .env
# Edit .env and add your GEMINI_API_KEY=...
```
*(If `GEMINI_API_KEY` is not set, AshaCare AI automatically serves a bilingual Kannada & English rule-based fallback.)*

### 2. Run the Application
**Windows PowerShell (VS Code / Antigravity Terminal):**
```powershell
cd "C:\Users\nayan\OneDrive\Desktop\asha care"
& "C:\Users\nayan\AppData\Local\Python\bin\python.exe" -m streamlit run app.py
```

**Git Bash:**
```bash
cd "/c/Users/nayan/OneDrive/Desktop/asha care"
/c/Users/nayan/AppData/Local/Python/bin/python.exe -m streamlit run app.py
```

*(If running inside `.venv`, first install dependencies with `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and then run `.\.venv\Scripts\python.exe -m streamlit run app.py`.)*

Open **http://localhost:8501** in your browser.

### 3. Run All Automated Tests
```powershell
& "C:\Users\nayan\AppData\Local\Python\bin\python.exe" -m unittest discover -s tests -p "test_*.py" -v
```

## Hackathon Demo Accounts (Synthetic)
- **ASHA Worker:** `asha@ashacare.in` / `9845011111` / `ASHA-KA-MYS-101`
- **Doctor / Medical Officer:** `doctor@ashacare.in` / `9845022222` / `MO-KA-MYS-04`
- **Administrator:** `admin@ashacare.in` / `9845033333` / `ADM-KA-BLR-01`
- **Password:** `DemoUser@2026`

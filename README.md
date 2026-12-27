# ApplyPilot AI — Resume-First Universal Job Form Autofill

**Upload once. Extract everything. Verify once. Autofill intelligently.**

ApplyPilot AI extracts structured professional data from your PDF/DOCX resume into a reusable verified profile, detects job application questions in any supported form, autofills matching fields safely, highlights missing/uncertain fields, and always leaves final submission to **you**.

---

## Architecture (v2)

1. **Module 1 — Resume Intelligence** (`backend/app/resume/`)
   - Multi-engine PDF parser (`PyMuPDF` → `pdfplumber` → `pypdf` → optional `Tesseract OCR` fallback)
   - DOCX parser (`python-docx`) reading headers, footers, paragraphs, tables, and embedded hyperlinks
   - Section detector & structured extractor across all categories: **Personal, Professional, Education, Experience, Skills, Projects, Certifications, Achievements, Profiles**
   - Optional **Ollama** structured-output refinement (`OLLAMA_ENABLED=true` in `backend/.env`)
   - Validation & confidence scoring; **non-resume fields** (DOB, work authorization, visa sponsorship, expected salary, notice period) are **never guessed**
2. **Module 2 — Central Profile Database** (`backend/app/profile/`, `backend/app/core/database.py`)
   - Zero-setup local **SQLite** by default
   - Ready-to-run **Supabase PostgreSQL + private Storage** schema in [`backend/supabase_schema.sql`](backend/supabase_schema.sql)
   - Multi-version resume management, profile verification/confirmation, completeness alerts, and reusable Custom Q&A Bank
3. **Module 3 — Universal Form Intelligence** (`backend/app/forms/`)
   - Platform detection (`Greenhouse`, `Lever`, `Ashby`, `Workday`, `LinkedIn`, `Naukri`, `Internshala`, `Wellfound`, `Google Forms`, etc.)
   - Multi-signal matching across profile fields + saved custom answers + dropdown/radio option resolution
   - Sensitive field protection (never touches passwords, OTPs, CAPTCHAs, cards, or government IDs)
   - LangGraph orchestration (`backend/app/agents/resume_graph.py`, `form_graph.py`)
4. **Module 4 — Chrome Autofill Extension** (`extension/`)
   - Manifest V3 side-panel extension inspired by JobWizard
   - React/Vue/Angular-compatible value injection (`input`/`change`/`blur` events)
   - Green outline = filled, amber dashed outline = missing/uncertain, blue dashed outline = manual file upload
   - Answer missing questions inline inside the side panel & optionally save them to your profile for future jobs
5. **Module 5 — Human Approval**
   - ApplyPilot **never auto-submits** applications — review every answer and click Submit manually.

---

## Quick Start

### 1. Start Backend & Dashboard
Double-click `run_backend.bat` or run:
```powershell
cd d:\ApplyPilot_AI\backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Open:
- **Dashboard & Verification UI:** http://127.0.0.1:8000
- **Demo Job Application Form:** http://127.0.0.1:8000/demo-form
- **FastAPI Interactive Docs:** http://127.0.0.1:8000/docs

### 2. Install Chrome Extension (Developer Mode)
1. Open Chrome and navigate to `chrome://extensions`
2. Enable **Developer mode** (top right)
3. Click **Load unpacked** and select `d:\ApplyPilot_AI\extension`
4. Pin **ApplyPilot AI** in your Chrome toolbar

### 3. End-to-End Flow
1. Open http://127.0.0.1:8000 and upload your **PDF or DOCX resume**
2. Review the side-by-side extraction workbench and click **Confirm & Save Verified Profile**
3. Open **Missing Info & Q&A** to fill non-resume details once (work authorization, notice period, expected salary, etc.)
4. Open http://127.0.0.1:8000/demo-form (or any real job application portal)
5. Click the **ApplyPilot AI** extension icon → **Analyze & Autofill**
6. Review highlighted fields, fill any amber missing fields inline (check *Save to profile* to reuse forever), attach your resume file, and manually submit!

---

## API Endpoints (`/api/v1`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/resumes` | List uploaded resume versions |
| `POST` | `/api/v1/resumes/upload` | Upload PDF/DOCX resume (`?auto_extract=true` optional) |
| `POST` | `/api/v1/resumes/{id}/extract` | Run Resume Intelligence extraction |
| `GET` | `/api/v1/resumes/{id}/extraction` | Retrieve extraction results |
| `PATCH` | `/api/v1/resumes/{id}/activate` | Set active resume version |
| `PATCH` | `/api/v1/profile/confirm` | Confirm & verify extracted profile |
| `GET` | `/api/v1/profile` | Retrieve verified profile & custom answers |
| `PATCH` | `/api/v1/profile` | Edit profile or dotted fields |
| `GET` | `/api/v1/profile/missing` | Missing resume & non-resume fields |
| `POST` | `/api/v1/profile/custom-answers` | Save reusable custom Q&A answer |
| `POST` | `/api/v1/forms/analyze` | Analyze detected form fields |
| `POST` | `/api/v1/forms/fill-plan` | Generate autofill instruction plan |
| `POST` | `/api/v1/applications` | Log autofilled job application |
| `GET` | `/api/v1/applications` | List tracked applications |

---

## Optional: Supabase & Ollama

Copy `backend/.env.example` to `backend/.env`:
- **Supabase:** Run `backend/supabase_schema.sql` in Supabase SQL Editor, then set `DATABASE_URL`, `STORAGE_MODE=supabase`, `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY`.
- **Ollama:** Install Ollama, pull a model (e.g. `ollama pull llama3.1:8b`), and set `OLLAMA_ENABLED=true`.

---

## Run Tests
```powershell
cd d:\ApplyPilot_AI\backend
python -m pytest -v
```

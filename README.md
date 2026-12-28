<p align="center">
  <img src="backend/app/static/assets/logo.png" alt="ApplyPilot AI Logo" width="96" />
</p>

<h1 align="center">ApplyPilot AI</h1>

<p align="center">
  <strong>Upload Once. Extract Everything. Autofill Intelligently.</strong><br />
  Resume-First Universal Job Form Autofill Engine &amp; Chrome Extension (MV3)
</p>

<p align="center">
  <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Chrome_Extension-MV3_v1.0.0-4285F4?style=flat-square&logo=googlechrome&logoColor=white" alt="Chrome MV3" />
  <img src="https://img.shields.io/badge/LangGraph-Orchestrated-10B981?style=flat-square" alt="LangGraph" />
  <img src="https://img.shields.io/badge/Human_in_the_Loop-Never_Auto_Submits-F59E0B?style=flat-square" alt="Human Approval" />
</p>

---

ApplyPilot AI extracts structured professional information from your **PDF/DOCX resume** (or **manual profile entry**) into a single verified profile, recognizes questions across supported job application portals, autofills matching answers safely, asks only about missing or uncertain information, and **always leaves final submission to you**.

## Screenshots

### Interactive Home Page & Animated Waterfall Background
![ApplyPilot AI Home Hero](docs/screenshots/home-hero.jpg)

### Top-to-Bottom 5-Stage Waterfall Pipeline
![ApplyPilot AI Waterfall Pipeline](docs/screenshots/waterfall-pipeline.jpg)

### Capabilities, Safety Guarantees & Supported Portals
![ApplyPilot AI Capabilities and Portals](docs/screenshots/capabilities-portals.jpg)

---

## Core Architecture (v2)

```mermaid
flowchart TD
    A["Resume Upload (PDF / DOCX) or Manual Profile"] --> B["Module 1 — Resume Intelligence<br/>pdfplumber · pypdf · python-docx · OCR · Pydantic"]
    B --> C["Module 2 — Central Profile Database<br/>SQLite (local) / Supabase PostgreSQL + Custom Q&A Bank"]
    C --> D["Module 3 — Universal Form Intelligence<br/>ATS Detection · Multi-Signal Matching · Validation"]
    D --> E["Module 4 — Chrome Autofill Extension (MV3)<br/>3D Flip Logo · Light/Dark Mode · Green/Amber Highlights"]
    E --> F["Module 5 — Human Approval<br/>Review All Answers & Submit Manually"]
```

### 1. Module 1 — Resume Intelligence (`backend/app/resume/`)
- **Multi-engine PDF parser** (`PyMuPDF` → `pdfplumber` → `pypdf` → optional `Tesseract OCR` fallback) with embedded hyperlink extraction.
- **DOCX parser** (`python-docx`) extracting headers, footers, paragraphs, tables, and XML hyperlinks.
- **Compound section detector & structured extractor** supporting headings like *Certifications & Recognition* and *Achievements & Leadership*, 2-line project headers (keeping project names clean and separate from tech stacks), wrapped PDF bullets, parenthesis-aware skills (`AWS (EC2, S3, IAM, VPC)`), and automatic repo/certificate link matching.
- **All 10 profile categories:** Personal, Professional, Education, Experience, Skills, Projects, Certifications, Achievements, Profile Links (GitHub, LinkedIn, Portfolio, LeetCode, Codeforces, CodeChef, etc.), and Non-Resume Additional Details.
- **Never guesses sensitive data:** Date of birth, work authorization, visa sponsorship, notice period, and expected salary stay blank until you explicitly provide them.
- **Optional local AI refinement:** Enable **Ollama** structured JSON extraction with `OLLAMA_ENABLED=true`.

### 2. Module 2 — Central Profile Database (`backend/app/profile/`, `backend/app/core/`)
- Zero-setup local **SQLite** by default (`backend/data/`, excluded from Git via `.gitignore`).
- Ready-to-run **Supabase PostgreSQL + private Storage** schema with RLS policies in [`backend/supabase_schema.sql`](backend/supabase_schema.sql).
- **Manual Profile Mode:** Anyone can build, edit, and verify a complete profile without uploading a resume.
- Multi-version resume management, profile confirmation/verification, completeness alerts, and a reusable **Custom Q&A Bank**.

### 3. Module 3 — Universal Form Intelligence (`backend/app/forms/`, `backend/app/agents/`)
- Orchestrated with **LangGraph** (`resume_graph.py`, `form_graph.py`).
- Platform detection for **Greenhouse, Lever, Ashby, Workday, LinkedIn Jobs, Naukri, Internshala, Wellfound, Indeed, SmartRecruiters, Google Forms**, and the built-in **Demo Portal**.
- Smart dropdown/radio option matching, `maxlength` & numeric constraint checks, and strict protection against touching passwords, OTPs, CAPTCHAs, credit cards, or government IDs.

### 4. Module 4 & 5 — Chrome Autofill Extension (`extension/`, v1.0.0)
- **3D Click-to-Flip AP Logo** (AP orbit monogram ↔ verified document icon).
- **Persistent Light & Dark Mode** pill toggle with animated ambient aurora gradients.
- **4-Tile Quick Action Grid:** *Auto Fill Forms*, *Smart Suggestions*, *Manage Profile*, *Activity Logs*.
- React/Vue/Angular-safe value setters (`input` / `change` / `blur` events).
- Non-destructive color highlights: **Green** (filled), **Amber dashed** (missing/uncertain — answer inline & optionally *Save to profile*), **Blue dashed** (manual resume upload reminder).
- **Human-in-the-loop:** never auto-submits any application.

---

## Project Structure

```text
ApplyPilot_AI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, static routes & health check
│   │   ├── core/                # Config, security & SQLAlchemy database models
│   │   ├── schemas/             # Pydantic models (resume, profile, forms)
│   │   ├── resume/              # PDF/DOCX/OCR parsers, section detector, extractor, validator
│   │   ├── profile/             # Normalization, completeness & profile service
│   │   ├── forms/               # Detector, matcher, constraint validator, fill-plan builder
│   │   ├── agents/              # LangGraph resume & form workflows
│   │   ├── api/v1/              # REST routers (/resumes, /profile, /forms, /applications)
│   │   └── static/              # Interactive Home page, waterfall canvas, Studio UI & Demo form
│   ├── tests/                   # Automated pytest suite
│   ├── requirements.txt
│   ├── .env.example
│   └── supabase_schema.sql
├── extension/                   # Chrome Manifest V3 extension (v1.0.0)
│   ├── manifest.json
│   ├── background.js
│   ├── content.js / content.css
│   ├── sidepanel.html / .css / .js
│   └── icons/                   # 16x16, 48x48, 128x128 glossy rounded AP icons
├── docs/screenshots/            # README preview screenshots
├── run_backend.bat              # One-click Windows server launcher
└── README.md
```

---

## Quick Start

### 1. Start the Backend & Dashboard
Double-click [`run_backend.bat`](run_backend.bat) or run:
```powershell
cd d:\ApplyPilot_AI\backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Open:
- **Home & Profile Studio:** http://127.0.0.1:8000
- **Demo Job Application Form:** http://127.0.0.1:8000/demo-form
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

### 2. Install the Chrome Extension (Developer Mode)
1. Open Chrome and navigate to `chrome://extensions`
2. Enable **Developer mode** (top right)
3. Click **Load unpacked** and select `D:\ApplyPilot_AI\extension`
4. Pin **ApplyPilot AI** to your Chrome toolbar

### 3. Use the Workflow
1. On **Home**, click **Upload Resume** (PDF/DOCX) *or* **Create Profile Manually**.
2. Inspect extracted fields side-by-side under **Review & Profile** and click **Confirm & Save Verified Profile**.
3. Fill non-resume details once (work authorization, notice period, expected salary, etc.) in **Missing Info & Q&A**.
4. Open http://127.0.0.1:8000/demo-form (or any supported job portal), open the **ApplyPilot AI** side panel, and click **Auto Fill Forms**.
5. Answer any amber-highlighted missing fields inline, attach your resume file, review everything, and click **Submit** manually.

---

## REST API Endpoints (`/api/v1`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/resumes` | List uploaded resume versions |
| `POST` | `/api/v1/resumes/upload` | Upload PDF/DOCX resume (`?auto_extract=true` supported) |
| `POST` | `/api/v1/resumes/{id}/extract` | Run Resume Intelligence extraction pipeline |
| `GET` | `/api/v1/resumes/{id}/extraction` | Retrieve raw text, sections, links & extracted JSON |
| `GET` | `/api/v1/resumes/{id}/file` | Serve original uploaded file for side-by-side preview |
| `PATCH` | `/api/v1/resumes/{id}/activate` | Switch active resume version |
| `DELETE` | `/api/v1/resumes/{id}` | Delete a resume version |
| `GET` | `/api/v1/profile` | Retrieve verified profile, completeness & custom answers |
| `PATCH` | `/api/v1/profile/confirm` | Confirm & save verified profile (resume or manual) |
| `PATCH` | `/api/v1/profile` | Update profile or dotted nested fields |
| `GET` | `/api/v1/profile/missing` | List missing resume & non-resume fields |
| `POST` | `/api/v1/profile/custom-answers` | Save reusable screening-question answer |
| `POST` | `/api/v1/forms/analyze` | Analyze detected form fields against profile |
| `POST` | `/api/v1/forms/fill-plan` | Generate validated autofill instruction plan |
| `POST` | `/api/v1/applications` | Log autofilled job application |
| `GET` | `/api/v1/applications` | List tracked job applications |

---

## Optional Cloud & Local AI Upgrades

Copy [`backend/.env.example`](backend/.env.example) to `backend/.env`:
- **Supabase:** Run [`backend/supabase_schema.sql`](backend/supabase_schema.sql) in the Supabase SQL Editor, then configure `DATABASE_URL`, `STORAGE_MODE=supabase`, `SUPABASE_URL`, and `SUPABASE_SERVICE_ROLE_KEY`.
- **Ollama:** Install Ollama locally, pull a model (e.g. `ollama pull llama3.1:8b`), and set `OLLAMA_ENABLED=true`.

---

## Testing

```powershell
cd d:\ApplyPilot_AI\backend
python -m pytest -v
```

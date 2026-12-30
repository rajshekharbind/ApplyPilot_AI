from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

# Point tests to an isolated temporary SQLite database & upload dir
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

TEST_DATA = BACKEND_DIR / "data" / "test_run"
TEST_DATA.mkdir(parents=True, exist_ok=True)
os.environ["DATABASE_URL"] = f"sqlite:///{(TEST_DATA / 'test_applypilot.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(TEST_DATA / "uploads")
os.environ["OLLAMA_ENABLED"] = "false"
os.environ["API_KEY"] = ""
os.environ["STORAGE_MODE"] = "local"

from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def _build_sample_docx_bytes() -> bytes:
    doc = Document()
    doc.add_paragraph("Aarav Kumar")
    doc.add_paragraph("Full Stack & AI Engineer | Backend Developer")
    doc.add_paragraph("aarav.kumar@example.com | +91 9876543210 | Bengaluru, Karnataka, India")
    doc.add_paragraph("github.com/aaravkumar | linkedin.com/in/aaravkumar | leetcode.com/u/aaravkumar")

    doc.add_paragraph("SUMMARY")
    doc.add_paragraph("Computer Science undergrad building scalable FastAPI, React, and LangGraph systems.")

    doc.add_paragraph("EDUCATION")
    doc.add_paragraph("Indian Institute of Information Technology (IIIT) Bhagalpur | 2022 - 2026")
    doc.add_paragraph("B.Tech in Computer Science and Engineering | CGPA: 8.75/10")

    doc.add_paragraph("EXPERIENCE")
    doc.add_paragraph("NovaSoft Technologies | Software Engineering Intern | May 2025 - Jul 2025")
    doc.add_paragraph("• Built RESTful APIs using FastAPI and PostgreSQL reducing latency by 35%.")
    doc.add_paragraph("• Automated CI/CD pipelines with Docker and GitHub Actions.")

    doc.add_paragraph("SKILLS")
    doc.add_paragraph("Languages: Python, C++, TypeScript, SQL")
    doc.add_paragraph("Frameworks: FastAPI, React, Next.js, LangGraph, Tailwind CSS")
    doc.add_paragraph("Databases: PostgreSQL, MongoDB, Supabase, Redis")
    doc.add_paragraph("Tools: Git, Docker, AWS, Linux, Postman")

    doc.add_paragraph("PROJECTS")
    doc.add_paragraph("ApplyPilot AI | Python, FastAPI, React, Chrome Extension | https://github.com/aaravkumar/applypilot")
    doc.add_paragraph("• Built a resume-first autofill engine with intelligent form matching.")

    doc.add_paragraph("CERTIFICATIONS")
    doc.add_paragraph("AWS Certified Cloud Practitioner | Amazon Web Services | 2025")

    doc.add_paragraph("ACHIEVEMENTS")
    doc.add_paragraph("• Finalist at Smart India Hackathon 2024 among 1500+ teams.")
    doc.add_paragraph("• LeetCode Knight (Rating 1920), solved 650+ DSA problems.")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_health_and_static_pages():
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert "ApplyPilot AI" in client.get("/").text
        assert "NovaTech Labs" in client.get("/demo-form").text


def test_reject_invalid_file_type():
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/resumes/upload",
            files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
        )
        assert resp.status_code == 400


def test_full_resume_to_autofill_flow():
    docx_bytes = _build_sample_docx_bytes()
    with TestClient(app) as client:
        # 1. Upload & auto-extract
        up = client.post(
            "/api/v1/resumes/upload?auto_extract=true",
            files={
                "file": (
                    "Aarav_Kumar_Resume.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert up.status_code == 201, up.text
        resume = up.json()
        assert resume["is_active"] is True
        assert resume["extraction_status"] == "extracted"
        rid = resume["id"]

        # 2. Check extraction results
        ext_resp = client.get(f"/api/v1/resumes/{rid}/extraction")
        assert ext_resp.status_code == 200
        ext = ext_resp.json()
        p = ext["extracted_profile"]

        assert p["personal"]["full_name"] == "Aarav Kumar"
        assert p["personal"]["email"] == "aarav.kumar@example.com"
        assert "98765" in p["personal"]["phone"]
        assert "github.com/aaravkumar" in p["profiles"]["github"].lower()
        assert "linkedin.com/in/aaravkumar" in p["profiles"]["linkedin"].lower()
        assert "leetcode.com/u/aaravkumar" in p["profiles"]["leetcode"].lower()
        assert len(p["education"]) >= 1
        assert "iiit" in p["education"][0]["institution"].lower()
        assert "8.75" in p["education"][0]["cgpa_or_score"]
        assert "Python" in p["skills"]["languages"]
        assert "FastAPI" in p["skills"]["frameworks"]
        assert "PostgreSQL" in p["skills"]["databases"]
        assert len(p["experience"]) >= 1
        assert len(p["projects"]) >= 1
        assert len(p["certifications"]) >= 1
        assert len(p["achievements"]) >= 2

        # Non-resume fields MUST NOT be guessed!
        assert p["additional"]["date_of_birth"] == ""
        assert p["additional"]["work_authorization"] == ""
        assert p["additional"]["expected_salary"] == ""
        assert p["additional"]["notice_period"] == ""

        # 3. Confirm profile
        conf = client.patch(
            "/api/v1/profile/confirm",
            json={"resume_id": rid, "profile": p, "confirm": True},
        )
        assert conf.status_code == 200
        prof_resp = conf.json()
        assert prof_resp["is_verified"] is True

        # 4. Missing fields endpoint lists non-resume details
        missing = client.get("/api/v1/profile/missing").json()
        missing_keys = {m["key"] for m in missing["missing_fields"]}
        assert "additional.work_authorization" in missing_keys
        assert "additional.notice_period" in missing_keys
        assert "additional.expected_salary" in missing_keys

        # 5. User provides non-resume details + a custom answer
        client.patch(
            "/api/v1/profile",
            json={
                "updates": {
                    "additional.work_authorization": "Yes, authorized to work",
                    "additional.notice_period": "Immediate",
                    "additional.expected_salary": "14 LPA",
                }
            },
        )
        qa = client.post(
            "/api/v1/profile/custom-answers",
            json={
                "question_text": "Why do you want to join NovaTech Labs?",
                "answer_text": "I love building high-impact AI developer tools and backend APIs.",
            },
        )
        assert qa.status_code == 201

        # 6. Analyze & generate fill plan for a job application form
        form_payload = {
            "url": "https://boards.greenhouse.io/novatech/jobs/12345",
            "page_title": "SDE Intern @ NovaTech",
            "company": "NovaTech Labs",
            "job_title": "Software Engineer Intern",
            "fields": [
                {"field_id": "f1", "label": "First Name", "name": "first_name", "input_type": "text", "required": True},
                {"field_id": "f2", "label": "Email Address", "name": "email", "input_type": "email", "required": True},
                {"field_id": "f3", "label": "Resume / CV", "name": "resume", "input_type": "file", "required": True},
                {"field_id": "f4", "label": "LinkedIn Profile", "name": "linkedin", "input_type": "url"},
                {
                    "field_id": "f5",
                    "label": "Are you legally authorized to work?",
                    "name": "work_auth",
                    "tag": "select",
                    "input_type": "select-one",
                    "required": True,
                    "options": [{"value": "yes", "text": "Yes"}, {"value": "no", "text": "No"}],
                },
                {"field_id": "f6", "label": "Expected Salary", "name": "salary", "input_type": "text", "required": True},
                {"field_id": "f7", "label": "Account Password", "name": "password", "input_type": "password"},
                {"field_id": "f8", "label": "Why do you want to join NovaTech Labs?", "name": "why_join", "tag": "textarea", "input_type": "textarea", "required": True},
                {"field_id": "f9", "label": "What is your favorite book?", "name": "fav_book", "input_type": "text"},
                {"field_id": "f10", "label": "Date of Birth", "name": "dob", "input_type": "date"},
            ],
        }
        plan = client.post("/api/v1/forms/fill-plan", json=form_payload)
        assert plan.status_code == 200
        data = plan.json()
        assert data["platform"] == "greenhouse"

        fill_map = {a["field_id"]: a for a in data["fill_actions"]}
        missing_map = {a["field_id"]: a for a in data["missing_fields"]}
        skipped_map = {a["field_id"]: a for a in data["skipped_fields"]}

        assert fill_map["f1"]["value"] == "Aarav"
        assert fill_map["f2"]["value"] == "aarav.kumar@example.com"
        assert "linkedin.com/in/aaravkumar" in fill_map["f4"]["value"].lower()
        assert fill_map["f5"]["option_value"] == "yes"
        assert fill_map["f6"]["value"] == "14 LPA"
        assert "developer tools" in fill_map["f8"]["value"]

        assert skipped_map["f3"]["status"] == "file_upload"
        assert skipped_map["f7"]["status"] == "skip_sensitive"

        assert "f9" in missing_map  # Unrecognized question asked, not guessed!
        assert "f10" in missing_map  # DOB not provided yet, asked, not guessed!

        # 7. Save & retrieve application record
        app_rec = client.post(
            "/api/v1/applications",
            json={
                "job_title": "Software Engineer Intern",
                "company": "NovaTech Labs",
                "job_url": form_payload["url"],
                "platform": data["platform"],
                "fields_total": 10,
                "fields_filled": len(data["fill_actions"]),
                "fields_missing": len(data["missing_fields"]),
                "answers": {"First Name": "Aarav"},
            },
        )
        assert app_rec.status_code == 201
        listed = client.get("/api/v1/applications").json()
        assert len(listed) == 1
        assert listed[0]["company"] == "NovaTech Labs"


def test_two_line_projects_compound_headings_and_wrapped_bullets():
    from app.resume.extractor import extract_structured_profile
    from app.resume.section_detector import detect_sections

    raw = """Raj Shekhar
+91 9170879955 | raj@example.com
Education
Indian Institute of Information Technology, Bhagalpur – B.Tech., Computer Science and Engineering 2023 – 2027
CGPA: 7.2
Experience
Workafy (Software Development Engineer Intern) | Remote Aug 2025 – Oct 2025
• Built responsive UI and backend APIs for a marketplace serving 50K+ users; built 15+ reusable
components, reducing frontend load time by 30%. Live Demo
Projects
CloudVault – Secure Cloud File Storage Platform 2026
Python, Django, Django REST Framework, SQLite, AWS S3, Celery, Redis | GitHub
• Built a secure cloud file platform with JWT authentication.
Smart Agriculture Query and Advisory System 2026
React, FastAPI, LangGraph, Gemini, TensorFlow, OpenCV, FAISS | GitHub | Live Demo
• Built an AI agriculture platform for farming assistance.
Achievements & Leadership
• Finalist in AlgoUniversity Contest; secured Top 5 at Hacktopia
Hackathon among 100+ teams.
Certifications & Recognition
• ServiceNow Certified Application Developer (CAD) | ServiceNow | Jul 2026 | Certificate
• Oracle Agentic AI Foundations Associate – Oracle | Jun 2026 | Certificate
Skills
Cloud and Tools: AWS (EC2, S3, IAM, VPC), Docker, Kubernetes, Git, GitHub
"""
    links = [
        "https://github.com/u/CloudVault",
        "https://github.com/u/Smart-Agriculture-Query-and-Advisory-System",
        "https://drive.google.com/file/d/aaa/view",
        "https://drive.google.com/file/d/bbb/view",
    ]
    sections = detect_sections(raw)
    assert "achievements" in sections
    assert "certifications" in sections

    profile, _, _ = extract_structured_profile(raw, sections, links)
    # Education branch must NOT match "Information Technology" from IIIT!
    assert profile.education[0].institution == "Indian Institute of Information Technology, Bhagalpur"
    assert profile.education[0].branch == "Computer Science and Engineering"

    # Experience company/role/location/wrapped bullet
    assert profile.experience[0].company == "Workafy"
    assert profile.experience[0].designation == "Software Development Engineer Intern"
    assert profile.experience[0].location == "Remote"
    assert "components, reducing frontend load time" in profile.experience[0].responsibilities[0]
    assert "Live Demo" not in profile.experience[0].responsibilities[0]

    # Projects: NO tech stack as project name, NO "GitHub Live Demo" in technologies
    assert len(profile.projects) == 2
    assert profile.projects[0].name == "CloudVault – Secure Cloud File Storage Platform"
    assert "Django REST Framework" in profile.projects[0].technologies
    assert profile.projects[0].url == "https://github.com/u/CloudVault"
    assert profile.projects[1].name == "Smart Agriculture Query and Advisory System"
    assert "FastAPI" in profile.projects[1].technologies
    assert all("live demo" not in t.lower() for t in profile.projects[1].technologies)

    # Certifications & Achievements cleanly separated
    assert len(profile.certifications) == 2
    assert profile.certifications[0].issuer == "ServiceNow"
    assert profile.certifications[1].issuer == "Oracle"
    assert profile.certifications[0].credential_url == "https://drive.google.com/file/d/aaa/view"
    assert len(profile.achievements) == 1
    assert "Hacktopia Hackathon" in profile.achievements[0].description

    # Parenthesis-aware skills split
    assert "AWS (EC2, S3, IAM, VPC)" in profile.skills.cloud_devops

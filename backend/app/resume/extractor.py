from __future__ import annotations

import json
import re
from typing import Dict, List, Optional, Tuple

import httpx

from app.core.config import settings
from app.schemas.resume import (
    AchievementEntry,
    CertificationEntry,
    EducationEntry,
    ExperienceEntry,
    PersonalInfo,
    ProfessionalInfo,
    ProfilesLinks,
    ProjectEntry,
    SkillsInfo,
    StructuredProfileData,
)

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4,6}"
)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"')\]]+", re.IGNORECASE)
DATE_RANGE_RE = re.compile(
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|\d{2}/\d{4})"
    r"\s*(?:-|–|—|to)\s*"
    r"(Present|Current|Ongoing|Till\s+Date|Now|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{4}|\d{2}/\d{4})",
    re.IGNORECASE,
)
TRAILING_YEAR_RE = re.compile(r"\s+\b(20\d{2}|19\d{2})\b\s*$")
CGPA_RE = re.compile(
    r"(?:CGPA|CPI|GPA|SGPA|Grade)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?(?:\s*/\s*\d{1,2}(?:\.\d+)?)?)"
    r"|(\d{1,2}\.\d{1,2}\s*/\s*(?:10|4)(?:\.0+)?)"
    r"|(\d{2,3}(?:\.\d{1,2})?\s*%)",
    re.IGNORECASE,
)
DEGREE_RE = re.compile(
    r"\b(B\.?\s*Tech\.?|M\.?\s*Tech\.?|B\.?\s*E\.?|M\.?\s*E\.?|B\.?\s*Sc\.?|M\.?\s*Sc\.?|"
    r"Bachelor(?:'s)?(?:\s+of\s+[A-Za-z]+)?|Master(?:'s)?(?:\s+of\s+[A-Za-z]+)?|"
    r"BCA|MCA|BBA|MBA|Ph\.?\s*D\.?|Diploma|Class\s*(?:XII|X|12|10)|Higher\s+Secondary|"
    r"Secondary\s+School|Matriculation|Intermediate|12th|10th)\b",
    re.IGNORECASE,
)
# Prefer specific long branches first!
BRANCH_RE = re.compile(
    r"\b(Computer\s+Science\s*(?:and|&)\s*Engineering|Computer\s+Science|CSE|"
    r"Electronics\s*(?:and|&)\s*Communication(?:\s+Engineering)?|ECE|"
    r"Electrical\s*(?:and|&)\s*Electronics(?:\s+Engineering)?|EEE|EE|"
    r"Mathematics\s*(?:and|&)\s*Computing|"
    r"Information\s+Technology|Mechatronics|Mechanical(?:\s+Engineering)?|"
    r"Civil(?:\s+Engineering)?|Data\s+Science|Artificial\s+Intelligence|"
    r"Machine\s+Learning|Software\s+Engineering)\b",
    re.IGNORECASE,
)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[•▪◦‣▸►●\-*–—]+|\d+[.)])\s+")

LINK_LABEL_WORDS = {
    "github", "github repo", "repo", "repository", "live demo", "live", "demo",
    "link", "code", "source", "source code", "website", "deployed", "certificate",
    "credential", "view", "view certificate", "verify",
}

CANONICAL_SKILL_MAP = {
    "cpp": "C++", "c++": "C++", "c#": "C#", "sql": "SQL", "html": "HTML", "html5": "HTML5",
    "css": "CSS", "css3": "CSS3", "php": "PHP", "aws": "AWS", "gcp": "GCP", "ci/cd": "CI/CD",
    "dsa": "DSA", "oop": "OOP", "oops": "OOP", "dbms": "DBMS", "jwt": "JWT", "rbac": "RBAC",
    "os": "Operating Systems", "cn": "Computer Networks", "nlp": "NLP",
    "llm": "LLMs", "llms": "LLMs", "rag": "RAG", "api": "API",
    "rest api": "REST APIs", "rest apis": "REST APIs", "restful apis": "REST APIs",
    "vs code": "VS Code", "vscode": "VS Code",
    "postgresql": "PostgreSQL", "postgres": "PostgreSQL",
    "mysql": "MySQL", "mongodb": "MongoDB", "sqlite": "SQLite",
    "apache kafka": "Apache Kafka", "kafka": "Kafka",
    "fastapi": "FastAPI", "django rest framework": "Django REST Framework",
    "pytorch": "PyTorch", "tensorflow": "TensorFlow", "opencv": "OpenCV",
    "faiss": "FAISS", "celery": "Celery", "bullmq": "BullMQ", "nestjs": "NestJS",
    "socket.io": "Socket.IO", "socketio": "Socket.IO",
    "langchain": "LangChain", "langgraph": "LangGraph", "sqlalchemy": "SQLAlchemy",
    "github": "GitHub", "gitlab": "GitLab", "javascript": "JavaScript",
    "typescript": "TypeScript", "nodejs": "Node.js", "node.js": "Node.js",
    "reactjs": "React.js", "react.js": "React.js", "react": "React.js",
    "nextjs": "Next.js", "next.js": "Next.js",
    "express": "Express.js", "express.js": "Express.js",
    "tailwindcss": "Tailwind CSS", "tailwind": "Tailwind CSS", "tailwind css": "Tailwind CSS",
    "scikit-learn": "Scikit-learn", "sklearn": "Scikit-learn",
    "openai": "OpenAI", "gemini": "Gemini", "power bi": "Power BI",
    "pgvector": "pgvector", "chromadb": "ChromaDB", "websockets": "WebSockets",
}

SKILL_TAXONOMY: Dict[str, List[str]] = {
    "languages": [
        "python", "c++", "c#", "java", "javascript", "typescript", "go", "golang",
        "rust", "kotlin", "swift", "php", "ruby", "scala", "sql", "html5", "html",
        "css3", "css", "bash", "shell", "dart", "solidity", "c",
    ],
    "frameworks": [
        "react.js", "next.js", "vue.js", "angular", "svelte", "node.js", "express.js",
        "django rest framework", "django", "fastapi", "flask", "spring boot",
        "nestjs", "tailwind css", "bootstrap", "redux", "graphql", "socket.io",
        "pytorch", "tensorflow", "keras", "opencv", "scikit-learn", "pandas", "numpy",
        "langchain", "langgraph", "streamlit", "flutter", "react native", "prisma",
        "sqlalchemy", "celery", "bullmq", "websockets", "rest apis", "rest api", "jwt",
    ],
    "databases": [
        "postgresql", "mysql", "mongodb", "sqlite", "redis", "apache kafka", "kafka",
        "elasticsearch", "dynamodb", "firebase", "firestore", "supabase", "oracle",
        "cassandra", "neo4j", "faiss", "pinecone", "chromadb", "qdrant", "pgvector", "sql server",
    ],
    "cloud_devops": [
        "aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "terraform",
        "ci/cd", "github actions", "jenkins", "nginx", "linux", "vercel", "netlify",
        "render", "railway", "heroku", "cloudflare", "prometheus", "grafana", "opentelemetry", "helm",
    ],
    "tools": [
        "git", "github", "gitlab", "bitbucket", "vs code", "postman", "jira",
        "figma", "jupyter", "colab", "swagger", "pytest", "jest", "cypress", "playwright",
        "selenium", "webpack", "npm", "pnpm", "yarn", "poetry", "ollama", "openai",
        "gemini", "huggingface", "pydantic", "power bi", "tableau", "excel",
    ],
    "core_cs": [
        "data structures and algorithms", "data structures", "algorithms", "dsa",
        "oop", "dbms", "operating systems", "computer networks", "system design",
        "machine learning", "deep learning", "nlp", "computer vision", "llms", "rag",
        "distributed systems",
    ],
    "soft_skills": [
        "communication", "leadership", "teamwork", "problem solving", "problem-solving",
        "time management", "collaboration", "adaptability", "critical thinking",
        "mentoring", "agile", "scrum", "presentation",
    ],
}

ROLE_KEYWORDS = (
    "intern", "engineer", "developer", "analyst", "scientist", "architect", "manager",
    "designer", "consultant", "lead", "researcher", "associate", "trainee", "fellow",
    "coordinator", "secretary", "president", "mentor", "tutor", "volunteer", "maintainer",
)
INSTITUTION_KEYWORDS = (
    "university", "institute", "college", "school", "iiit", "iit", "nit", "bits",
    "academy", "polytechnic", "vidyalaya", "public school", "convent", "dps", "dav", "b.i.c",
)
TRAILING_LINK_LABELS_RE = re.compile(
    r"(?:\s*[|–—]?\s*\b(?:Live\s+Demo|GitHub\s+Repo|View\s+Certificate|Certificate|GitHub|Demo|Repo|Code|Source)\b)+\s*$",
    re.IGNORECASE,
)


def _clean_bullet(line: str) -> str:
    cleaned = BULLET_PREFIX_RE.sub("", line).strip()
    return TRAILING_LINK_LABELS_RE.sub("", cleaned).strip(" |,")


def _dedupe_preserve(items: List[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        clean = item.strip()
        if not clean:
            continue
        key = clean.lower()
        if key not in seen:
            seen.add(key)
            out.append(clean)
    return out


def _split_csv_paren_aware(text: str) -> List[str]:
    """Split on commas/pipes/semicolons WITHOUT breaking text inside parentheses like AWS (EC2, S3, IAM)."""
    items: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch in ",;|•" and depth == 0:
            part = "".join(buf).strip()
            if part:
                items.append(part)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        items.append(tail)
    return items


def _pretty_skill(skill: str) -> str:
    clean = skill.strip()
    low = clean.lower()
    if low in CANONICAL_SKILL_MAP:
        return CANONICAL_SKILL_MAP[low]
    return clean.title() if clean.islower() else clean


def _word_match_skill(token: str, text: str) -> bool:
    """Strict word-boundary skill match so 'css' doesn't match 'tailwind css' accidentally and 'sql' doesn't match 'sqlite'."""
    escaped = re.escape(token)
    pat = re.compile(r"(?<![A-Za-z0-9+#.])" + escaped + r"(?![A-Za-z0-9+#])", re.IGNORECASE)
    return bool(pat.search(text))


def _is_tech_stack_line(line: str) -> bool:
    """Detect a project tech-stack subtitle like 'Python, Django, SQLite | GitHub | Live Demo'."""
    if BULLET_PREFIX_RE.match(line):
        return False
    # Remove link labels at the end after '|'
    segments = [s.strip() for s in line.split("|") if s.strip()]
    non_link_segs = [s for s in segments if s.lower() not in LINK_LABEL_WORDS]
    if not non_link_segs:
        return False
    main = ", ".join(non_link_segs)
    comma_count = main.count(",")
    has_link_suffix = len(non_link_segs) < len(segments)
    known_hits = len(_extract_known_skills(main))
    if comma_count >= 2 and known_hits >= 2:
        return True
    if has_link_suffix and (comma_count >= 1 or known_hits >= 1):
        return True
    # Also handle lines where every comma-separated token is short (tech list)
    tokens = _split_csv_paren_aware(main)
    if len(tokens) >= 3 and all(len(t.split()) <= 4 for t in tokens):
        return True
    return False


def _extract_tech_from_stack_line(line: str) -> List[str]:
    segments = [s.strip() for s in line.split("|") if s.strip()]
    non_link_segs = [s for s in segments if s.lower() not in LINK_LABEL_WORDS]
    techs: List[str] = []
    for seg in non_link_segs:
        for tok in _split_csv_paren_aware(seg):
            clean = tok.strip(" .")
            if clean and clean.lower() not in LINK_LABEL_WORDS and len(clean) <= 45:
                techs.append(_pretty_skill(clean))
    return _dedupe_preserve(techs)


def _extract_known_skills(text: str) -> List[str]:
    found: List[str] = []
    for skills_list in SKILL_TAXONOMY.values():
        for skill in skills_list:
            if _word_match_skill(skill, text):
                # Avoid matching 'sql' inside 'mysql'/'postgresql'/'sqlite' (already handled by boundary)
                found.append(_pretty_skill(skill))
    # Remove redundant substrings when canonical version exists
    low_set = {s.lower() for s in found}
    filtered = []
    for s in _dedupe_preserve(found):
        sl = s.lower()
        if sl == "kafka" and "apache kafka" in low_set:
            continue
        if sl == "rest api" and "rest apis" in low_set:
            continue
        if sl == "data structures" and "data structures and algorithms" in low_set:
            continue
        if sl == "algorithms" and "data structures and algorithms" in low_set:
            continue
        if sl == "css" and "tailwind css" in low_set and not _word_match_skill("css", re.sub(r"tailwind\s+css", "", text, flags=re.IGNORECASE)):
            continue
        if sl == "git" and "github" in low_set and not _word_match_skill("git", re.sub(r"github", "", text, flags=re.IGNORECASE)):
            continue
        filtered.append(s)
    return filtered


def _extract_links_and_profiles(raw_text: str, embedded_links: List[str]) -> Tuple[ProfilesLinks, List[str]]:
    found: List[str] = list(embedded_links)
    for m in URL_RE.findall(raw_text):
        found.append(m.rstrip(".,;)"))

    bare_re = re.compile(
        r"\b((?:github|linkedin|leetcode|codeforces|codechef|hackerrank|kaggle|medium)\."
        r"(?:com|in|io|org)/[A-Za-z0-9_.\-/]+)",
        re.IGNORECASE,
    )
    for m in bare_re.findall(raw_text):
        found.append("https://" + m.rstrip(".,;)"))

    all_links: List[str] = []
    seen = set()
    for link in found:
        if not link:
            continue
        norm = link.strip()
        if norm.lower().startswith("mailto:"):
            continue
        if norm.lower().startswith("www."):
            norm = "https://" + norm
        key = norm.lower().rstrip("/")
        if key not in seen:
            seen.add(key)
            all_links.append(norm)

    profiles = ProfilesLinks()
    other: List[str] = []
    for url in all_links:
        low = url.lower()
        if "github.com" in low and not profiles.github:
            profiles.github = url
        elif "linkedin.com" in low and not profiles.linkedin:
            profiles.linkedin = url
        elif "leetcode.com" in low and not profiles.leetcode:
            profiles.leetcode = url
        elif "codeforces.com" in low and not profiles.codeforces:
            profiles.codeforces = url
        elif "codechef.com" in low and not profiles.codechef:
            profiles.codechef = url
        elif "hackerrank.com" in low and not profiles.hackerrank:
            profiles.hackerrank = url
        elif "kaggle.com" in low and not profiles.kaggle:
            profiles.kaggle = url
        elif ("twitter.com" in low or "x.com/" in low) and not profiles.twitter:
            profiles.twitter = url
        elif "medium.com" in low and not profiles.medium:
            profiles.medium = url
        else:
            if not profiles.portfolio and any(
                hint in low for hint in (".vercel.app", ".netlify.app", ".github.io", ".me", ".dev", "portfolio")
            ):
                profiles.portfolio = url
            else:
                other.append(url)
    profiles.other_links = other[:20]
    return profiles, all_links


def _extract_personal(header_text: str, raw_text: str) -> PersonalInfo:
    info = PersonalInfo()
    search_pool = header_text or raw_text[:1200]

    email_match = EMAIL_RE.search(search_pool) or EMAIL_RE.search(raw_text)
    if email_match:
        info.email = email_match.group(0).strip()

    for m in PHONE_RE.finditer(search_pool):
        candidate = m.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 13:
            info.phone = candidate
            break
    if not info.phone:
        for m in PHONE_RE.finditer(raw_text):
            candidate = m.group(0).strip()
            digits = re.sub(r"\D", "", candidate)
            if 10 <= len(digits) <= 13:
                info.phone = candidate
                break

    header_lines = [ln.strip() for ln in header_text.splitlines() if ln.strip()]
    for line in header_lines[:5]:
        cleaned = re.sub(r"\s+", " ", line).strip()
        if any(tok in cleaned.lower() for tok in ("@", "http", "www.", "github", "linkedin", "phone", "email", "resume", "cv")):
            continue
        if re.search(r"\d{3,}", cleaned):
            continue
        name_part = cleaned.split("|")[0].split("•")[0].strip()
        words = name_part.split()
        if 1 <= len(words) <= 5 and all(re.match(r"^[A-Za-z][A-Za-z.'-]*$", w) for w in words):
            info.full_name = name_part.title() if name_part.isupper() else name_part
            info.first_name = words[0].title() if words[0].isupper() else words[0]
            info.last_name = " ".join(w.title() if w.isupper() else w for w in words[1:])
            break

    loc_re = re.compile(
        r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?),\s*([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)(?:,\s*(India|USA|United States|UK|Canada|Germany|Singapore|Remote))?\b"
    )
    for line in header_lines[:6]:
        if "@" in line or "http" in line.lower():
            continue
        for seg in re.split(r"[|•·]", line):
            seg = seg.strip()
            if info.full_name and seg.lower() == info.full_name.lower():
                continue
            if re.search(r"\b(?:location|address)\s*:", seg, re.IGNORECASE):
                val = re.sub(r"^.*?\b(?:location|address)\s*:\s*", "", seg, flags=re.IGNORECASE).strip()
                info.location = val
                parts = [p.strip() for p in val.split(",") if p.strip()]
                if len(parts) >= 1:
                    info.city = parts[0]
                if len(parts) >= 2:
                    info.state = state_or_country = parts[1]
                if len(parts) >= 3:
                    info.country = parts[2]
                break
            m = loc_re.search(seg)
            if m and not any(k in seg.lower() for k in INSTITUTION_KEYWORDS):
                city, state_or_country, country = m.group(1), m.group(2), m.group(3)
                info.city = city
                info.state = state_or_country
                if country:
                    info.country = country
                    info.location = f"{city}, {state_or_country}, {country}"
                else:
                    info.location = f"{city}, {state_or_country}"
                break
        if info.location:
            break

    return info


def _extract_education(edu_text: str) -> List[EducationEntry]:
    if not edu_text.strip():
        return []
    entries: List[EducationEntry] = []
    lines = [ln.strip() for ln in edu_text.splitlines() if ln.strip()]

    groups: List[List[str]] = []
    cur: List[str] = []
    for line in lines:
        low = line.lower()
        is_bullet = bool(BULLET_PREFIX_RE.match(line))
        has_inst = any(k in low for k in INSTITUTION_KEYWORDS)
        has_deg = bool(DEGREE_RE.search(line))
        starts_new = (
            (has_inst or has_deg)
            and not is_bullet
            and len(cur) >= 1
            and not (len(cur) == 1 and not DEGREE_RE.search(cur[0]) and has_deg and not has_inst)
        )
        if starts_new and (any(DEGREE_RE.search(x) for x in cur) or has_inst):
            groups.append(cur)
            cur = [line]
        else:
            cur.append(line)
    if cur:
        groups.append(cur)

    for grp in groups:
        joined = " | ".join(grp)
        entry = EducationEntry()

        date_m = DATE_RANGE_RE.search(joined)
        if date_m:
            entry.start_year = date_m.group(1).strip()
            entry.end_year = date_m.group(2).strip()
        else:
            years = re.findall(r"\b(19\d{2}|20\d{2})\b", joined)
            if years:
                entry.end_year = years[-1]
                if len(years) >= 2:
                    entry.start_year = years[0]

        cgpa_m = CGPA_RE.search(joined)
        if cgpa_m:
            entry.cgpa_or_score = next(g for g in cgpa_m.groups() if g).strip()

        deg_m = DEGREE_RE.search(joined)
        if deg_m:
            entry.degree = deg_m.group(0).strip().rstrip(".")

        # Extract clean institution name by splitting on pipe / en-dash / em-dash
        degree_segment = ""
        for line in grp:
            clean = _clean_bullet(line)
            if BULLET_PREFIX_RE.match(line):
                entry.highlights.append(clean)
                continue
            segments = [s.strip() for s in re.split(r"\s*[|–—]\s*", clean) if s.strip()]
            if not entry.institution and any(k in clean.lower() for k in INSTITUTION_KEYWORDS):
                inst_seg = next(
                    (s for s in segments if any(k in s.lower() for k in INSTITUTION_KEYWORDS)),
                    segments[0],
                )
                inst = DATE_RANGE_RE.sub("", inst_seg).strip(" |,-–—")
                entry.institution = re.sub(r"\s{2,}", " ", inst)
                # Collect non-institution segments as degree/branch search pool (avoids matching "Information Technology" inside "IIIT"!)
                other_segs = [s for s in segments if s != inst_seg]
                if other_segs:
                    degree_segment = " ".join(other_segs)
            elif not degree_segment:
                degree_segment = clean

        # Match branch from the degree segment first, NOT from the university name!
        branch_source = degree_segment if degree_segment else re.sub(
            r"Indian\s+Institute\s+of\s+Information\s+Technology", "", joined, flags=re.IGNORECASE
        )
        br_m = BRANCH_RE.search(branch_source)
        if br_m:
            entry.branch = br_m.group(0).strip()

        if not entry.institution and grp:
            first_seg = re.split(r"\s*[|–—]\s*", _clean_bullet(grp[0]))[0]
            entry.institution = DATE_RANGE_RE.sub("", first_seg).strip(" |,-–—")

        if entry.institution or entry.degree:
            entries.append(entry)

    return entries


def _parse_company_role_header(line: str) -> Tuple[str, str, str, str, str]:
    """Parse headers like 'Workafy (Software Development Engineer Intern) | Remote Aug 2025 – Oct 2025'."""
    start_date, end_date = "", ""
    date_m = DATE_RANGE_RE.search(line)
    if date_m:
        start_date = date_m.group(1).strip()
        end_date = date_m.group(2).strip()

    cleaned = DATE_RANGE_RE.sub("", line).strip(" |,-–—")
    # Remove trailing standalone link labels
    cleaned = TRAILING_LINK_LABELS_RE.sub("", cleaned).strip(" |,-–—")
    parts = [p.strip() for p in re.split(r"\s*[|—]\s*", cleaned) if p.strip()]

    company, designation, location = "", "", ""
    # Pattern: "Company (Role)" or "Role (Company)"
    if parts:
        paren_m = re.match(r"^(.+?)\s*\(([^)]+)\)\s*$", parts[0])
        if paren_m:
            left, right = paren_m.group(1).strip(), paren_m.group(2).strip()
            if any(k in right.lower() for k in ROLE_KEYWORDS):
                company, designation = left, right
            else:
                designation, company = left, right
            if len(parts) >= 2:
                location = parts[1]
        else:
            subparts = [p.strip() for p in re.split(r"\s+–\s+|\s+at\s+", cleaned) if p.strip()]
            if len(parts) >= 2:
                if any(k in parts[0].lower() for k in ROLE_KEYWORDS):
                    designation, company = parts[0], parts[1]
                else:
                    company, designation = parts[0], parts[1]
                if len(parts) >= 3:
                    location = parts[2]
            elif len(subparts) >= 2:
                if any(k in subparts[0].lower() for k in ROLE_KEYWORDS):
                    designation, company = subparts[0], subparts[1]
                else:
                    company, designation = subparts[0], subparts[1]
            elif len(parts) == 1:
                if any(k in parts[0].lower() for k in ROLE_KEYWORDS):
                    designation = parts[0]
                else:
                    company = parts[0]

    return company, designation, location, start_date, end_date


def _extract_experience(exp_text: str) -> List[ExperienceEntry]:
    if not exp_text.strip():
        return []
    entries: List[ExperienceEntry] = []
    lines = [ln.strip() for ln in exp_text.splitlines() if ln.strip()]

    groups: List[List[str]] = []
    cur: List[str] = []
    for line in lines:
        is_bullet = bool(BULLET_PREFIX_RE.match(line))
        has_date = bool(DATE_RANGE_RE.search(line))
        # Wrapped bullet continuation: starts lowercase or continues previous bullet without date/parens header
        is_continuation = (
            bool(cur)
            and not is_bullet
            and not has_date
            and (line[0].islower() or (len(cur) >= 2 and BULLET_PREFIX_RE.match(cur[-1]) and "(" not in line))
        )
        if is_continuation:
            # Append to the previous bullet line
            cur[-1] = cur[-1].rstrip() + " " + line
            continue

        if cur and not is_bullet and has_date:
            if len(cur) == 1 and not DATE_RANGE_RE.search(cur[0]) and not BULLET_PREFIX_RE.match(cur[0]):
                cur.append(line)
            else:
                groups.append(cur)
                cur = [line]
        else:
            cur.append(line)
    if cur:
        groups.append(cur)

    for grp in groups:
        entry = ExperienceEntry()
        header_lines: List[str] = []
        bullets: List[str] = []
        for line in grp:
            if BULLET_PREFIX_RE.match(line):
                bullets.append(_clean_bullet(line))
            else:
                header_lines.append(line)

        if header_lines:
            c, d, loc, sd, ed = _parse_company_role_header(header_lines[0])
            entry.company, entry.designation, entry.location = c, d, loc
            entry.start_date, entry.end_date = sd, ed

            if len(header_lines) >= 2:
                c2, d2, loc2, sd2, ed2 = _parse_company_role_header(header_lines[1])
                entry.company = entry.company or c2
                entry.designation = entry.designation or d2
                entry.location = entry.location or loc2
                entry.start_date = entry.start_date or sd2
                entry.end_date = entry.end_date or ed2

        role_text = f"{entry.designation} {entry.company}".lower()
        if "intern" in role_text:
            entry.employment_type = "Internship"
        elif "maintainer" in role_text or "volunteer" in role_text:
            entry.employment_type = "Open Source / Club"

        entry.responsibilities = bullets
        entry.technologies = _extract_known_skills(" ".join(bullets))[:12]

        if entry.company or entry.designation or entry.responsibilities:
            entries.append(entry)

    return entries


def _extract_skills(skills_text: str, raw_text: str) -> SkillsInfo:
    info = SkillsInfo()
    source_text = skills_text if skills_text.strip() else raw_text

    # Parse labeled skill lines using parenthesis-aware splitter
    for line in skills_text.splitlines():
        clean = _clean_bullet(line)
        if ":" in clean:
            label, values = clean.split(":", 1)
            label_low = label.lower()
            raw_items = _split_csv_paren_aware(values)
            items = [_pretty_skill(x) for x in raw_items if x and len(x) <= 55]
            if any(k in label_low for k in ("language", "programming")):
                info.languages.extend(items)
            elif any(k in label_low for k in ("framework", "librar", "web", "frontend", "backend")):
                info.frameworks.extend(items)
            elif any(k in label_low for k in ("database", "db", "storage", "messag")):
                info.databases.extend(items)
            elif any(k in label_low for k in ("cloud", "devops", "infra", "deployment")):
                info.cloud_devops.extend(items)
            elif any(k in label_low for k in ("core", "course", "concept", "cs", "subject", "ai", "ml")):
                info.core_cs.extend(items)
            elif any(k in label_low for k in ("soft", "interpersonal")):
                info.soft_skills.extend(items)
            elif any(k in label_low for k in ("tool", "platform", "software")):
                info.tools.extend(items)
            else:
                info.other.extend(items)
        else:
            # Unlabeled skills lines
            for tok in _split_csv_paren_aware(clean):
                if tok and len(tok) <= 45:
                    info.other.append(_pretty_skill(tok))

    # Only fall back to taxonomy scan if labeled parsing produced nothing
    if not any([info.languages, info.frameworks, info.databases, info.cloud_devops, info.tools, info.core_cs]):
        for category, tokens in SKILL_TAXONOMY.items():
            bucket = getattr(info, category)
            for tok in tokens:
                if _word_match_skill(tok, source_text):
                    bucket.append(_pretty_skill(tok))

    for cat in ("languages", "frameworks", "databases", "tools", "cloud_devops", "core_cs", "soft_skills", "other"):
        setattr(info, cat, _dedupe_preserve(getattr(info, cat)))

    combined = (
        info.languages + info.frameworks + info.databases + info.tools
        + info.cloud_devops + info.core_cs + info.soft_skills + info.other
    )
    info.all = _dedupe_preserve(combined)
    return info


def _match_project_url(project_name: str, all_links: List[str]) -> str:
    if not project_name:
        return ""
    # Build meaningful keywords from project title (before dash/colon)
    base = re.split(r"\s*[–—:|]\s*", project_name)[0].strip()
    compact_base = re.sub(r"[^a-z0-9]", "", base.lower())
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9]{3,}", base) if w.lower() not in {"and", "the", "for", "with", "system", "platform"}]

    best_url = ""
    best_score = 0
    for url in all_links:
        low_url = url.lower()
        # Skip personal profile homepages
        if re.match(r"^https?://(?:www\.)?(?:github\.com/[^/]+/?|linkedin\.com/.*|leetcode\.com/.*|codeforces\.com/.*|codechef\.com/.*|drive\.google\.com/.*)$", low_url):
            continue
        compact_url = re.sub(r"[^a-z0-9]", "", low_url)
        score = 0
        if len(compact_base) >= 4 and compact_base in compact_url:
            score += 10
        score += sum(2 for w in words if w in low_url)
        if "github.com/" in low_url and score > 0:
            score += 1  # Slight preference for repo URL when tied
        if score > best_score:
            best_score = score
            best_url = url
    return best_url if best_score >= 2 else ""


def _extract_projects(proj_text: str, all_links: List[str]) -> List[ProjectEntry]:
    if not proj_text.strip():
        return []
    entries: List[ProjectEntry] = []
    lines = [ln.strip() for ln in proj_text.splitlines() if ln.strip()]

    cur: Optional[ProjectEntry] = None
    for line in lines:
        is_bullet = bool(BULLET_PREFIX_RE.match(line))

        if is_bullet:
            if cur is None:
                cur = ProjectEntry()
            clean = _clean_bullet(line)
            lm = URL_RE.search(line)
            if lm and not cur.url:
                cur.url = lm.group(0).rstrip(".,;)")
            cur.highlights.append(clean)
            continue

        # Wrapped bullet continuation
        if cur and cur.highlights and line[0].islower():
            cur.highlights[-1] = cur.highlights[-1].rstrip() + " " + _clean_bullet(line)
            continue

        # Tech-stack line immediately following a project title (e.g. "Python, Django, SQLite | GitHub | Live Demo")
        if cur and not cur.highlights and _is_tech_stack_line(line):
            lm = URL_RE.search(line)
            if lm and not cur.url:
                cur.url = lm.group(0).rstrip(".,;)")
            cur.technologies = _dedupe_preserve(cur.technologies + _extract_tech_from_stack_line(line))
            continue

        # Otherwise this starts a NEW project title line!
        if cur and (cur.name or cur.highlights):
            entries.append(cur)

        cur = ProjectEntry()
        title_line = line
        lm = URL_RE.search(title_line)
        if lm:
            cur.url = lm.group(0).rstrip(".,;)")
            title_line = title_line.replace(lm.group(0), "")

        date_m = DATE_RANGE_RE.search(title_line)
        if date_m:
            cur.start_date = date_m.group(1).strip()
            cur.end_date = date_m.group(2).strip()
            title_line = DATE_RANGE_RE.sub("", title_line)
        else:
            yr_m = TRAILING_YEAR_RE.search(title_line)
            if yr_m:
                cur.end_date = yr_m.group(1)
                title_line = TRAILING_YEAR_RE.sub("", title_line)

        parts = [
            p.strip(" ,-–—")
            for p in title_line.split("|")
            if p.strip(" ,-–—") and p.strip().lower() not in LINK_LABEL_WORDS
        ]
        if parts:
            cur.name = parts[0]
            if len(parts) >= 2:
                extra_techs = _extract_tech_from_stack_line(" | ".join(parts[1:]))
                cur.technologies = _dedupe_preserve(extra_techs)

    if cur and (cur.name or cur.highlights):
        entries.append(cur)

    # Finalize descriptions, fallback tech extraction & link matching
    for entry in entries:
        entry.description = " ".join(entry.highlights[:3]).strip()
        if not entry.technologies:
            entry.technologies = _extract_known_skills(entry.description)[:10]
        if not entry.url:
            entry.url = _match_project_url(entry.name, all_links)

    return entries


def _extract_certifications(cert_text: str, all_links: List[str]) -> List[CertificationEntry]:
    if not cert_text.strip():
        return []
    entries: List[CertificationEntry] = []
    cert_links = [u for u in all_links if "drive.google.com" in u.lower() or "coursera.org" in u.lower() or "credly.com" in u.lower() or "certificate" in u.lower()]

    lines = [ln.strip() for ln in cert_text.splitlines() if ln.strip()]
    merged: List[str] = []
    for line in lines:
        is_bullet = bool(BULLET_PREFIX_RE.match(line))
        if merged and not is_bullet and line[0].islower():
            merged[-1] = merged[-1].rstrip() + " " + line
        else:
            merged.append(line)

    for idx, raw in enumerate(merged):
        line = _clean_bullet(raw)
        if not line:
            continue
        entry = CertificationEntry()
        url_m = URL_RE.search(line)
        if url_m:
            entry.credential_url = url_m.group(0).rstrip(".,;)")
            line = line.replace(url_m.group(0), "").strip(" |,-–—")
        date_m = re.search(
            r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|20\d{2})\b",
            line,
            re.IGNORECASE,
        )
        if date_m:
            entry.issue_date = date_m.group(1).strip()
            line = line.replace(date_m.group(0), "").strip(" |,-–—()")

        parts = [
            p.strip(" |,-–—")
            for p in re.split(r"\s*[|—–]\s*|\s+by\s+|\s+from\s+", line)
            if p.strip(" |,-–—") and p.strip().lower() not in LINK_LABEL_WORDS
        ]
        if parts:
            entry.name = parts[0]
            if len(parts) >= 2:
                entry.issuer = parts[1]
        else:
            entry.name = line

        if not entry.credential_url and idx < len(cert_links) and len(merged) == len(cert_links):
            entry.credential_url = cert_links[idx]

        if entry.name:
            entries.append(entry)
    return entries


def _extract_achievements(ach_text: str) -> List[AchievementEntry]:
    if not ach_text.strip():
        return []
    entries: List[AchievementEntry] = []
    raw_lines = [ln.strip() for ln in ach_text.splitlines() if ln.strip()]

    # Merge PDF line-wrapped achievement bullets!
    merged: List[str] = []
    for line in raw_lines:
        is_bullet = bool(BULLET_PREFIX_RE.match(line))
        if merged and not is_bullet and (line[0].islower() or not merged[-1].endswith(".")):
            merged[-1] = merged[-1].rstrip() + " " + line
        else:
            merged.append(line)

    for raw in merged:
        line = _clean_bullet(raw)
        if not line:
            continue
        low = line.lower()
        cat = "general"
        if any(k in low for k in ("hackathon", "sih", "smart india")):
            cat = "hackathon"
        elif any(k in low for k in ("leetcode", "codeforces", "codechef", "rating", "contest", "rank", "solved", "knight", "specialist", "pupil", "star")):
            cat = "competitive_programming"
        elif any(k in low for k in ("award", "winner", "finalist", "medal", "scholarship")):
            cat = "award"

        url_m = URL_RE.search(line)
        url = url_m.group(0).rstrip(".,;)") if url_m else ""
        date_m = re.search(r"\b(20\d{2})\b", line)
        entries.append(
            AchievementEntry(
                title=line[:90] + ("..." if len(line) > 90 else ""),
                description=line,
                category=cat,
                date=date_m.group(1) if date_m else "",
                url=url,
            )
        )
    return entries


def _infer_professional(
    sections: Dict[str, str],
    header_text: str,
    experience: List[ExperienceEntry],
    education: List[EducationEntry],
    skills: SkillsInfo,
) -> ProfessionalInfo:
    prof = ProfessionalInfo()
    summary_text = sections.get("summary", "").strip()
    if summary_text:
        prof.summary = re.sub(r"\s+", " ", summary_text)

    header_lines = [ln.strip() for ln in header_text.splitlines() if ln.strip()]
    for line in header_lines[1:4]:
        if "@" in line or "http" in line.lower() or re.search(r"\d{5,}", line):
            continue
        if any(k in line.lower() for k in ROLE_KEYWORDS + ("student", "fresher", "graduate", "full stack", "backend", "frontend", "ai")):
            prof.headline = line.strip(" |-•")
            break
    if not prof.headline:
        if experience and experience[0].designation:
            prof.headline = experience[0].designation
        elif education and education[0].degree:
            branch_part = f" in {education[0].branch}" if education[0].branch else ""
            prof.headline = f"{education[0].degree}{branch_part} Candidate"

    if experience:
        prof.current_company = experience[0].company
        prof.current_title = experience[0].designation
        full_time = [
            e for e in experience
            if e.employment_type not in ("Internship", "Open Source / Club")
            and "intern" not in f"{e.designation} {e.company}".lower()
        ]
        if full_time:
            prof.experience_level = "entry" if len(full_time) == 1 else "mid"
            prof.total_experience_years = float(len(full_time))
        else:
            prof.experience_level = "intern"
            prof.total_experience_years = 0.0
    else:
        prof.experience_level = "fresher"
        prof.total_experience_years = 0.0

    return prof


def _try_ollama_refinement(
    raw_text: str, baseline: StructuredProfileData
) -> Tuple[StructuredProfileData, str]:
    """Optional Ollama structured extraction; merges only non-empty verified JSON fields."""
    if not settings.ollama_enabled:
        return baseline, "deterministic"

    prompt = (
        "Extract structured resume information strictly as JSON matching the schema below. "
        "Do NOT invent or guess fields not present in the resume text (leave missing fields empty). "
        "Do NOT fill date_of_birth, work_authorization, expected_salary, or notice_period.\n\n"
        f"Schema keys: personal, professional, education, experience, skills, projects, "
        f"certifications, achievements, profiles.\n\n"
        f"Resume Text:\n{raw_text[:9000]}"
    )
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
    }
    try:
        with httpx.Client(timeout=45.0) as client:
            resp = client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                json=payload,
            )
            resp.raise_for_status()
            parsed = json.loads(resp.json().get("response", "{}"))
            merged = baseline.model_dump()
            for section_key in ("personal", "professional", "profiles"):
                if isinstance(parsed.get(section_key), dict):
                    for k, v in parsed[section_key].items():
                        if k in merged[section_key] and not merged[section_key][k] and v:
                            merged[section_key][k] = v
            for list_key in ("education", "experience", "projects", "certifications", "achievements"):
                if isinstance(parsed.get(list_key), list) and parsed[list_key] and not merged[list_key]:
                    merged[list_key] = parsed[list_key]
            return StructuredProfileData.model_validate(merged), f"ollama:{settings.ollama_model}"
    except Exception:
        return baseline, "deterministic (ollama_unavailable)"


def extract_structured_profile(
    raw_text: str,
    sections: Dict[str, str],
    embedded_links: Optional[List[str]] = None,
) -> Tuple[StructuredProfileData, List[str], str]:
    """Extract all resume categories cleanly into a Pydantic StructuredProfileData object."""
    links_in = embedded_links or []
    header_text = sections.get("header", raw_text[:800])

    personal = _extract_personal(header_text, raw_text)
    profiles, all_links = _extract_links_and_profiles(raw_text, links_in)
    education = _extract_education(sections.get("education", ""))
    experience = _extract_experience(sections.get("experience", ""))
    skills = _extract_skills(sections.get("skills", ""), raw_text)
    projects = _extract_projects(sections.get("projects", ""), all_links)
    certifications = _extract_certifications(sections.get("certifications", ""), all_links)
    achievements = _extract_achievements(sections.get("achievements", ""))
    professional = _infer_professional(sections, header_text, experience, education, skills)

    baseline = StructuredProfileData(
        personal=personal,
        professional=professional,
        education=education,
        experience=experience,
        skills=skills,
        projects=projects,
        certifications=certifications,
        achievements=achievements,
        profiles=profiles,
    )

    refined, engine = _try_ollama_refinement(raw_text, baseline)
    return refined, all_links, engine

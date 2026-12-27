from __future__ import annotations

from urllib.parse import urlparse


PLATFORM_SIGNATURES = [
    ("greenhouse", ("greenhouse.io", "boards.greenhouse.io", "job-boards.greenhouse.io")),
    ("lever", ("lever.co", "jobs.lever.co")),
    ("ashby", ("ashbyhq.com", "jobs.ashbyhq.com")),
    ("workday", ("myworkdayjobs.com", "workday.com")),
    ("linkedin", ("linkedin.com/jobs", "linkedin.com")),
    ("naukri", ("naukri.com",)),
    ("internshala", ("internshala.com",)),
    ("wellfound", ("wellfound.com", "angel.co")),
    ("indeed", ("indeed.com",)),
    ("smartrecruiters", ("smartrecruiters.com",)),
    ("icims", ("icims.com",)),
    ("bamboohr", ("bamboohr.com",)),
    ("zoho_recruit", ("zohorecruit.",)),
    ("google_forms", ("docs.google.com/forms",)),
    ("applypilot_demo", ("/demo-form",)),
]


def detect_platform(url: str, page_title: str = "") -> str:
    low_url = (url or "").lower()
    for name, markers in PLATFORM_SIGNATURES:
        if any(m in low_url for m in markers):
            return name
    host = urlparse(low_url).netloc
    if "careers" in host or "jobs" in host:
        return "company_careers"
    if "applypilot" in (page_title or "").lower() and "demo" in (page_title or "").lower():
        return "applypilot_demo"
    return "generic"

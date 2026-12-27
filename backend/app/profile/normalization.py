from __future__ import annotations

import re

from app.schemas.resume import StructuredProfileData


def normalize_url(url: str) -> str:
    val = (url or "").strip()
    if not val:
        return ""
    if val.lower().startswith("www."):
        val = "https://" + val
    if not val.lower().startswith(("http://", "https://")) and "." in val:
        val = "https://" + val
    return val.rstrip("/") if val.count("/") >= 3 else val


def normalize_phone(phone: str) -> str:
    raw = (phone or "").strip()
    if not raw:
        return ""
    # Preserve leading '+' if international
    plus = "+" if raw.startswith("+") else ""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return f"{digits[:5]} {digits[5:]}" if plus == "" else f"+{digits}"
    if plus:
        return f"+{digits}"
    return raw


def normalize_profile(profile: StructuredProfileData) -> StructuredProfileData:
    """Normalize names, email, phone, URLs, and deduplicate skill lists."""
    data = profile.model_copy(deep=True)

    # Personal
    data.personal.full_name = re.sub(r"\s+", " ", data.personal.full_name).strip()
    if data.personal.full_name and (not data.personal.first_name or not data.personal.last_name):
        parts = data.personal.full_name.split()
        if not data.personal.first_name and parts:
            data.personal.first_name = parts[0]
        if not data.personal.last_name and len(parts) > 1:
            data.personal.last_name = " ".join(parts[1:])
    elif not data.personal.full_name and data.personal.first_name:
        data.personal.full_name = f"{data.personal.first_name} {data.personal.last_name}".strip()

    data.personal.email = data.personal.email.strip().lower()
    data.personal.phone = normalize_phone(data.personal.phone)
    data.personal.location = re.sub(r"\s+", " ", data.personal.location).strip()

    # Profile links
    for field in ("github", "linkedin", "portfolio", "leetcode", "codeforces", "codechef", "hackerrank", "kaggle", "twitter", "medium"):
        setattr(data.profiles, field, normalize_url(getattr(data.profiles, field)))

    # Project URLs
    for proj in data.projects:
        proj.url = normalize_url(proj.url)

    # Rebuild skills.all cleanly
    all_skills = []
    seen = set()
    for cat in ("languages", "frameworks", "databases", "tools", "cloud_devops", "core_cs", "soft_skills", "other"):
        cleaned = []
        for s in getattr(data.skills, cat):
            val = s.strip()
            if not val:
                continue
            low = val.lower()
            cleaned.append(val)
            if low not in seen:
                seen.add(low)
                all_skills.append(val)
        setattr(data.skills, cat, cleaned)
    for s in data.skills.all:
        val = s.strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            all_skills.append(val)
    data.skills.all = all_skills

    return data

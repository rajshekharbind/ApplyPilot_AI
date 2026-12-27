from __future__ import annotations

import re
from typing import Dict, List

from app.schemas.resume import StructuredProfileData, ValidationReport

EMAIL_CHECK = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_extracted_profile(
    profile: StructuredProfileData,
    detected_sections: List[str],
    extractor_engine: str = "deterministic",
) -> ValidationReport:
    warnings: List[str] = []
    scores: Dict[str, float] = {}

    # Personal
    p_hits = sum(
        1 for v in (profile.personal.full_name, profile.personal.email, profile.personal.phone, profile.personal.location) if v
    )
    scores["personal"] = round(p_hits / 4.0, 2)
    if not profile.personal.full_name:
        warnings.append("Full name could not be confidently detected — please verify.")
    if not profile.personal.email:
        warnings.append("Email address is missing from the extracted profile.")
    elif not EMAIL_CHECK.match(profile.personal.email):
        warnings.append(f"Email '{profile.personal.email}' looks unusual — please check.")
    if not profile.personal.phone:
        warnings.append("Phone number was not detected in the resume.")

    # Education
    scores["education"] = 1.0 if profile.education else 0.0
    if not profile.education:
        warnings.append("No education entries detected — add your degree/college manually.")

    # Experience
    scores["experience"] = 1.0 if profile.experience else 0.4

    # Skills
    scores["skills"] = 1.0 if len(profile.skills.all) >= 5 else round(len(profile.skills.all) / 5.0, 2)
    if not profile.skills.all:
        warnings.append("No technical skills detected.")

    # Projects
    scores["projects"] = 1.0 if profile.projects else 0.4

    # Profiles
    link_hits = sum(
        1 for v in (profile.profiles.github, profile.profiles.linkedin, profile.profiles.portfolio, profile.profiles.leetcode) if v
    )
    scores["profiles"] = min(1.0, round(link_hits / 2.0, 2))

    # Certifications & Achievements (bonus)
    scores["certifications"] = 1.0 if profile.certifications else 0.5
    scores["achievements"] = 1.0 if profile.achievements else 0.5

    weighted = (
        scores["personal"] * 0.30
        + scores["education"] * 0.20
        + scores["skills"] * 0.20
        + scores["experience"] * 0.12
        + scores["projects"] * 0.10
        + scores["profiles"] * 0.08
    )

    warnings.append(
        "Non-resume details (date of birth, work authorization, expected salary, notice period) "
        "are intentionally left blank until you provide them."
    )

    return ValidationReport(
        confidence_score=round(weighted * 100, 1),
        section_confidence=scores,
        warnings=warnings,
        detected_sections=detected_sections,
        extractor_engine=extractor_engine,
    )

from __future__ import annotations

import re
from typing import Dict, List, Tuple

SECTION_PATTERNS: List[Tuple[str, List[str]]] = [
    ("summary", [
        r"professional\s+summary", r"career\s+summary", r"executive\s+summary",
        r"summary", r"objective", r"career\s+objective", r"about\s+me", r"profile",
    ]),
    ("education", [
        r"education(?:\s*(?:&|and)\s*[a-z\s]+)?", r"academic\s+background", r"academics",
        r"qualifications", r"educational\s+qualifications",
    ]),
    ("experience", [
        r"work\s+experience", r"professional\s+experience", r"experience(?:\s*(?:&|and)\s*(?:leadership|internships?|projects?|activities))?",
        r"internships?(?:\s*(?:&|and)\s*[a-z\s]+)?", r"employment\s+history", r"career\s+history",
        r"work\s+history", r"positions?\s+of\s+responsibility",
    ]),
    ("projects", [
        r"projects?(?:\s*(?:&|and)\s*[a-z\s]+)?", r"personal\s+projects?", r"academic\s+projects?",
        r"key\s+projects?", r"selected\s+projects?", r"technical\s+projects?",
    ]),
    ("skills", [
        r"technical\s+skills?(?:\s*(?:&|and)\s*[a-z\s]+)?", r"skills?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"technologies(?:\s*(?:&|and)\s*[a-z\s]+)?", r"tech\s+stack", r"competencies",
        r"tools?\s*(?:&|and)\s*technologies", r"programming\s+skills?",
    ]),
    ("certifications", [
        r"certifications?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"licenses?(?:\s*[,&]\s*|\s+and\s+)certifications?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"certificates?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"courses?\s*(?:&|and)\s*certifications?",
        r"training\s*(?:&|and)\s*certifications?",
    ]),
    ("achievements", [
        r"achievements?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"honors?\s*(?:&|and)\s*awards?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"awards?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"accomplishments?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"competitive\s+programming(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"coding\s+profiles?",
        r"hackathons?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"extracurriculars?(?:\s*(?:&|and)\s*[a-z\s]+)?",
        r"leadership(?:\s*(?:&|and)\s*achievements?)?",
        r"honors?", r"recognitions?",
    ]),
    ("publications", [
        r"publications?", r"research\s+papers?", r"papers?",
    ]),
    ("languages", [
        r"languages?\s+known", r"spoken\s+languages?",
    ]),
]

COMPILED_SECTIONS: List[Tuple[str, re.Pattern[str]]] = [
    (
        name,
        re.compile(r"^\s*(?:" + "|".join(patterns) + r")\s*:?\s*$", re.IGNORECASE),
    )
    for name, patterns in SECTION_PATTERNS
]


def _normalize_heading_candidate(line: str) -> str:
    cleaned = re.sub(r"^[\W_]+|[\W_]+$", "", line.strip())
    return re.sub(r"\s+", " ", cleaned)


def detect_sections(raw_text: str) -> Dict[str, str]:
    """Split resume text into canonical sections while handling compound headings."""
    lines = raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    sections: Dict[str, List[str]] = {"header": []}
    current_section = "header"

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if sections[current_section] and sections[current_section][-1] != "":
                sections[current_section].append("")
            continue

        matched_section = None
        # Headings are short, never bullet items, and don't contain dates/percentages/urls
        is_bullet = bool(re.match(r"^[•▪◦‣▸►●\-*–—]\s+", stripped))
        has_sentence_end = stripped.endswith(".") or stripped.endswith(";")
        has_url_or_email = "@" in stripped or "http" in stripped.lower()
        has_digit = bool(re.search(r"\d", stripped))

        if (
            not is_bullet
            and not has_sentence_end
            and not has_url_or_email
            and not has_digit
            and len(stripped) <= 52
        ):
            candidate = _normalize_heading_candidate(stripped)
            for section_name, pattern in COMPILED_SECTIONS:
                if pattern.match(candidate):
                    matched_section = section_name
                    break

        if matched_section:
            current_section = matched_section
            sections.setdefault(current_section, [])
            continue

        sections.setdefault(current_section, []).append(stripped)

    return {
        key: "\n".join(vals).strip()
        for key, vals in sections.items()
        if "\n".join(vals).strip()
    }

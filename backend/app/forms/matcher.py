from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple

from app.schemas.forms import FormFieldInput, FormOption, MatchedFieldAction
from app.schemas.profile import CustomAnswerItem
from app.schemas.resume import StructuredProfileData

SENSITIVE_KEYWORDS = (
    "password", "passwd", "passcode", "otp", "one-time", "verification code",
    "captcha", "recaptcha", "credit card", "card number", "cvv", "iban",
    "ssn", "social security", "aadhaar", "pan card", "passport number",
)

FILE_RESUME_KEYWORDS = ("resume", "cv", "curriculum vitae")
FILE_COVER_KEYWORDS = ("cover letter", "coverletter")

# Ordered rules: (profile_key, label_desc, keywords, exclude_keywords)
FIELD_RULES: List[Tuple[str, str, Tuple[str, ...], Tuple[str, ...]]] = [
    ("personal.email", "Email Address", ("email", "e-mail", "email address", "mail id"), ("alternate", "referee", "manager", "emergency", "company email")),
    ("personal.first_name", "First Name", ("first name", "firstname", "given name", "fname", "first_name"), ("emergency", "referee", "father", "mother")),
    ("personal.last_name", "Last Name", ("last name", "lastname", "surname", "family name", "lname", "last_name"), ("emergency", "referee", "father", "mother")),
    ("personal.full_name", "Full Name", ("full name", "fullname", "your name", "candidate name", "applicant name", "name"), ("company", "college", "university", "school", "project", "first", "last", "file", "user", "father", "mother", "emergency", "preferred")),
    ("personal.phone", "Phone Number", ("phone", "mobile", "contact number", "telephone", "whatsapp", "cell", "tel"), ("emergency", "referee", "alt")),
    ("profiles.linkedin", "LinkedIn Profile", ("linkedin", "linked in"), ()),
    ("profiles.github", "GitHub Profile", ("github", "git hub"), ()),
    ("profiles.leetcode", "LeetCode Profile", ("leetcode", "leet code"), ()),
    ("profiles.codeforces", "Codeforces Profile", ("codeforces", "code forces"), ()),
    ("profiles.codechef", "CodeChef Profile", ("codechef", "code chef"), ()),
    ("profiles.hackerrank", "HackerRank Profile", ("hackerrank", "hacker rank"), ()),
    ("profiles.kaggle", "Kaggle Profile", ("kaggle",), ()),
    ("profiles.twitter", "Twitter / X Profile", ("twitter", "x.com", "x handle"), ()),
    ("profiles.portfolio", "Portfolio / Website", ("portfolio", "personal website", "website", "personal site", "blog", "demo url", "project url"), ("company website", "employer website")),
    ("personal.pincode", "Postal / ZIP Code", ("zip", "postal code", "pincode", "pin code"), ()),
    ("personal.city", "City", ("current city", "city", "hometown"), ("preferred", "university", "college", "company")),
    ("personal.state", "State / Province", ("state", "province", "region"), ("united states", "statement")),
    ("personal.country", "Country", ("country", "nation"), ("country code", "citizenship")),
    ("personal.address", "Street Address", ("street address", "mailing address", "permanent address", "address line", "home address", "address"), ("email", "ip address", "linkedin", "github", "url")),
    ("personal.location", "Current Location", ("current location", "location", "where are you located", "where are you based"), ("preferred", "relocate", "job location", "work location", "office")),
    ("education.institution", "College / University", ("university", "college", "institution", "institute", "school", "alma mater"), ("high school", "10th", "12th")),
    ("education.degree", "Degree", ("highest degree", "degree", "qualification", "education level"), ("percentage", "year")),
    ("education.branch", "Major / Branch", ("major", "branch", "field of study", "discipline", "specialization", "stream", "department"), ()),
    ("education.cgpa_or_score", "CGPA / GPA / Score", ("cgpa", "gpa", "cpi", "percentage", "grade point", "academic score"), ()),
    ("education.end_year", "Graduation Year", ("graduation year", "passing year", "year of graduation", "expected graduation", "end year", "completion year", "batch"), ()),
    ("education.start_year", "Education Start Year", ("start year", "admission year", "joining year"), ()),
    ("experience.company", "Current / Recent Company", ("current company", "current employer", "most recent company", "company name", "employer", "organization"), ("why", "about the company")),
    ("experience.designation", "Current / Recent Title", ("current title", "current role", "job title", "designation", "most recent title", "current position"), ("desired", "applying")),
    ("professional.total_experience_years", "Years of Experience", ("years of experience", "total experience", "work experience", "how many years", "experience in years", "relevant experience"), ()),
    ("professional.headline", "Professional Headline", ("headline", "tagline", "professional title"), ()),
    ("professional.summary", "Professional Summary", ("summary", "about yourself", "tell us about yourself", "bio", "introduction", "profile summary", "professional background", "short intro", "briefly describe yourself"), ()),
    ("skills.all", "Technical Skills", ("technical skills", "skills", "tech stack", "technologies", "key skills", "core competencies"), ("soft", "communication")),
    ("skills.languages", "Programming Languages", ("programming languages", "coding languages"), ("spoken", "fluency")),
    ("projects.summary", "Projects Summary", ("projects", "key projects", "portfolio project", "describe a project", "notable project"), ("project url", "github")),
    ("certifications.summary", "Certifications", ("certifications", "certificates", "licenses"), ()),
    ("achievements.summary", "Achievements", ("achievements", "awards", "honors", "accomplishments", "hackathons"), ()),
    ("additional.work_authorization", "Work Authorization", ("authorized to work", "work authorization", "legally authorized", "eligible to work", "right to work", "work permit"), ("sponsorship",)),
    ("additional.requires_sponsorship", "Visa Sponsorship", ("sponsorship", "require visa", "visa sponsor", "sponsor you"), ()),
    ("additional.notice_period", "Notice Period", ("notice period", "availability to join", "how soon can you join", "earliest start", "start date", "when can you start", "joining availability"), ("education", "graduation", "employment start", "birth")),
    ("additional.expected_salary", "Expected Salary / CTC", ("expected salary", "expected ctc", "desired salary", "salary expectation", "target compensation", "desired compensation", "compensation expectation", "expected pay"), ()),
    ("additional.current_salary", "Current Salary / CTC", ("current salary", "current ctc", "present ctc", "last drawn salary", "current compensation"), ()),
    ("additional.willing_to_relocate", "Willing to Relocate", ("relocate", "relocation", "open to relocating", "willing to travel"), ()),
    ("additional.preferred_locations", "Preferred Locations", ("preferred location", "preferred work location", "desired location"), ()),
    ("additional.date_of_birth", "Date of Birth", ("date of birth", "dob", "birth date", "birthday"), ()),
    ("additional.languages_spoken", "Languages Spoken", ("languages spoken", "spoken languages", "languages known"), ("programming",)),
    ("additional.gender", "Gender", ("gender", "sex"), ()),
    ("additional.ethnicity", "Ethnicity / Race", ("ethnicity", "hispanic", "latino", "race"), ()),
    ("additional.veteran_status", "Veteran Status", ("veteran",), ()),
    ("additional.disability_status", "Disability Status", ("disability", "handicap"), ()),
]

NON_RESUME_KEYS = {
    "additional.work_authorization",
    "additional.requires_sponsorship",
    "additional.notice_period",
    "additional.expected_salary",
    "additional.current_salary",
    "additional.willing_to_relocate",
    "additional.preferred_locations",
    "additional.date_of_birth",
    "additional.languages_spoken",
    "additional.gender",
    "additional.ethnicity",
    "additional.veteran_status",
    "additional.disability_status",
}


def _field_search_text(field: FormFieldInput) -> str:
    parts = [
        field.label,
        field.aria_label,
        field.placeholder,
        field.name.replace("_", " ").replace("-", " "),
        field.html_id.replace("_", " ").replace("-", " "),
        field.autocomplete.replace("-", " "),
        field.nearby_text,
    ]
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip().lower()


def _label_primary(field: FormFieldInput) -> str:
    return (field.label or field.aria_label or field.placeholder or field.name or field.html_id or "Unnamed field").strip()


def _get_profile_value(profile: StructuredProfileData, key: str) -> str:
    if key == "personal.first_name":
        return profile.personal.first_name or (profile.personal.full_name.split()[0] if profile.personal.full_name else "")
    if key == "personal.last_name":
        if profile.personal.last_name:
            return profile.personal.last_name
        parts = profile.personal.full_name.split()
        return " ".join(parts[1:]) if len(parts) > 1 else ""
    if key == "education.institution":
        return profile.education[0].institution if profile.education else ""
    if key == "education.degree":
        return profile.education[0].degree if profile.education else ""
    if key == "education.branch":
        return profile.education[0].branch if profile.education else ""
    if key == "education.cgpa_or_score":
        return profile.education[0].cgpa_or_score if profile.education else ""
    if key == "education.end_year":
        return profile.education[0].end_year if profile.education else ""
    if key == "education.start_year":
        return profile.education[0].start_year if profile.education else ""
    if key == "experience.company":
        return profile.experience[0].company if profile.experience else profile.professional.current_company
    if key == "experience.designation":
        return profile.experience[0].designation if profile.experience else profile.professional.current_title
    if key == "professional.total_experience_years":
        if profile.professional.total_experience_years is None:
            return ""
        v = profile.professional.total_experience_years
        return str(int(v)) if float(v).is_integer() else str(v)
    if key == "skills.all":
        return ", ".join(profile.skills.all[:25])
    if key == "skills.languages":
        return ", ".join(profile.skills.languages)
    if key == "projects.summary":
        if not profile.projects:
            return ""
        return " | ".join(
            f"{p.name}: {p.description or ', '.join(p.technologies)}"
            for p in profile.projects[:3]
            if p.name
        )
    if key == "certifications.summary":
        return ", ".join(c.name for c in profile.certifications if c.name)
    if key == "achievements.summary":
        return "; ".join(a.description or a.title for a in profile.achievements[:4] if a.title or a.description)
    if key == "personal.location":
        if profile.personal.location:
            return profile.personal.location
        bits = [b for b in (profile.personal.city, profile.personal.state, profile.personal.country) if b]
        return ", ".join(bits)
    if key == "personal.city":
        return profile.personal.city or (profile.personal.location.split(",")[0].strip() if profile.personal.location else "")
    if key == "personal.state":
        return profile.personal.state
    if key == "personal.country":
        return profile.personal.country

    # Direct dotted lookup (personal.*, professional.*, profiles.*, additional.*)
    section, _, attr = key.partition(".")
    if hasattr(profile, section):
        obj = getattr(profile, section)
        if hasattr(obj, attr):
            val = getattr(obj, attr)
            return str(val).strip() if val is not None else ""
    return ""


def _match_select_option(target_value: str, options: List[FormOption]) -> Optional[FormOption]:
    if not options or not target_value:
        return None
    low_target = target_value.strip().lower()

    # Exact value or text match
    for opt in options:
        if opt.value.strip().lower() == low_target or opt.text.strip().lower() == low_target:
            return opt

    # Semantic yes/no matching
    if low_target.startswith("yes") or low_target in {"true", "authorized", "citizen"}:
        for opt in options:
            ot = opt.text.strip().lower()
            ov = opt.value.strip().lower()
            if ot.startswith("yes") or ov in {"yes", "true", "1"} or "authorized" in ot:
                return opt
    if low_target.startswith("no") or low_target in {"false"}:
        for opt in options:
            ot = opt.text.strip().lower()
            ov = opt.value.strip().lower()
            if ot == "no" or ot.startswith("no,") or ot.startswith("no ") or ov in {"no", "false", "0"}:
                return opt

    # Substring match (e.g., "B.Tech" inside "Bachelor of Technology (B.Tech)")
    for opt in options:
        ot = opt.text.strip().lower()
        if not ot or "select" in ot or "choose" in ot:
            continue
        if low_target in ot or (len(ot) >= 3 and ot in low_target):
            return opt

    # Fuzzy match
    best_opt = None
    best_score = 0.0
    for opt in options:
        ot = opt.text.strip().lower()
        if not ot or "select" in ot:
            continue
        score = SequenceMatcher(None, low_target, ot).ratio()
        if score > best_score:
            best_score = score
            best_opt = opt
    return best_opt if best_score >= 0.72 else None


def _match_custom_answer(field_text: str, custom_answers: List[CustomAnswerItem]) -> Tuple[Optional[CustomAnswerItem], float]:
    if not custom_answers or not field_text:
        return None, 0.0
    best_item = None
    best_score = 0.0
    field_tokens = set(re.findall(r"[a-z0-9]{3,}", field_text))
    for item in custom_answers:
        q_low = item.question_text.lower()
        seq_score = SequenceMatcher(None, field_text, q_low).ratio()
        q_tokens = set(re.findall(r"[a-z0-9]{3,}", q_low))
        jaccard = (len(field_tokens & q_tokens) / len(field_tokens | q_tokens)) if (field_tokens and q_tokens) else 0.0
        score = max(seq_score, jaccard)
        if score > best_score:
            best_score = score
            best_item = item
    if best_item and best_score >= 0.62:
        return best_item, round(min(0.95, best_score), 2)
    return None, 0.0


def match_field_to_profile(
    field: FormFieldInput,
    profile: StructuredProfileData,
    custom_answers: List[CustomAnswerItem],
    active_resume_filename: Optional[str] = None,
) -> MatchedFieldAction:
    display_label = _label_primary(field)
    search_text = _field_search_text(field)
    # Use tighter text first (label/aria/name/id/placeholder) to avoid noisy nearby text collisions
    tight_text = re.sub(
        r"\s+",
        " ",
        " ".join(
            p for p in (
                field.label,
                field.aria_label,
                field.placeholder,
                field.name.replace("_", " ").replace("-", " "),
                field.html_id.replace("_", " ").replace("-", " "),
                field.autocomplete.replace("-", " "),
            )
            if p
        ),
    ).strip().lower()

    # 1. Sensitive field protection (passwords, OTP, captcha, cards, govt IDs)
    if field.input_type == "password" or any(k in tight_text for k in SENSITIVE_KEYWORDS):
        return MatchedFieldAction(
            field_id=field.field_id,
            label=display_label,
            input_type=field.input_type,
            required=field.required,
            status="skip_sensitive",
            reason="Sensitive or security field — ApplyPilot never autofills these.",
        )

    # 2. File uploads (resume / cover letter)
    if field.input_type == "file":
        if any(k in search_text for k in FILE_RESUME_KEYWORDS):
            msg = (
                f"Upload your active resume ({active_resume_filename}) manually."
                if active_resume_filename
                else "Upload your resume PDF/DOCX manually."
            )
            return MatchedFieldAction(
                field_id=field.field_id,
                label=display_label,
                input_type="file",
                required=field.required,
                status="file_upload",
                profile_key="resume.active_file",
                source="resume",
                value=active_resume_filename or "",
                reason=msg,
            )
        if any(k in search_text for k in FILE_COVER_KEYWORDS):
            return MatchedFieldAction(
                field_id=field.field_id,
                label=display_label,
                input_type="file",
                required=field.required,
                status="file_upload",
                reason="Optional cover letter upload — attach manually if needed.",
            )
        return MatchedFieldAction(
            field_id=field.field_id,
            label=display_label,
            input_type="file",
            required=field.required,
            status="file_upload",
            reason="File upload must be selected manually.",
        )

    # 3. Check if already filled on the page
    if field.current_value and field.current_value.strip() and field.input_type not in ("radio", "checkbox", "select-one"):
        return MatchedFieldAction(
            field_id=field.field_id,
            label=display_label,
            input_type=field.input_type,
            required=field.required,
            status="already_filled",
            value=field.current_value.strip(),
            confidence=1.0,
            reason="Field already has a value on the page.",
        )

    # 4. Try matching against saved Custom Answers first for exact long-form / custom questions
    custom_match, custom_conf = _match_custom_answer(tight_text or search_text, custom_answers)
    if custom_match and custom_conf >= 0.80:
        opt_val = None
        if field.options:
            matched_opt = _match_select_option(custom_match.answer_text, field.options)
            opt_val = matched_opt.value if matched_opt else None
        return MatchedFieldAction(
            field_id=field.field_id,
            label=display_label,
            input_type=field.input_type,
            required=field.required,
            status="fill",
            profile_key=f"custom:{custom_match.question_key}",
            source="custom_answer",
            value=custom_match.answer_text,
            option_value=opt_val,
            confidence=custom_conf,
            reason=f"Matched your saved answer for '{custom_match.question_text}'.",
            suggested_options=[o.text for o in field.options if o.text][:10],
        )

    # 5. Match against canonical profile field rules
    best_rule: Optional[Tuple[str, str, float]] = None
    for profile_key, rule_label, keywords, excludes in FIELD_RULES:
        if any(ex in tight_text for ex in excludes):
            continue
        for kw in keywords:
            matched = False
            score = 0.0
            if tight_text == kw:
                matched = True
                score = 0.99
            elif re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", tight_text):
                matched = True
                score = 0.92 if len(kw) >= 6 else 0.86
            elif kw in search_text and len(kw) >= 6 and not any(ex in search_text for ex in excludes):
                matched = True
                score = 0.78
            if matched and (best_rule is None or score > best_rule[2]):
                best_rule = (profile_key, rule_label, score)

    if best_rule:
        profile_key, rule_label, confidence = best_rule
        val = _get_profile_value(profile, profile_key)
        if not val:
            if profile_key in NON_RESUME_KEYS:
                reason = f"'{rule_label}' is not in your resume — please answer once to save it."
            else:
                reason = f"'{rule_label}' is currently missing from your profile."
            return MatchedFieldAction(
                field_id=field.field_id,
                label=display_label,
                input_type=field.input_type,
                required=field.required,
                status="missing",
                profile_key=profile_key,
                source="none",
                confidence=0.0,
                reason=reason,
                suggested_options=[o.text for o in field.options if o.text][:12],
                should_save_custom_answer=False,
            )

        # Resolve select / radio option if applicable
        option_value = None
        if field.options:
            matched_opt = _match_select_option(val, field.options)
            if not matched_opt:
                return MatchedFieldAction(
                    field_id=field.field_id,
                    label=display_label,
                    input_type=field.input_type,
                    required=field.required,
                    status="uncertain",
                    profile_key=profile_key,
                    source="profile",
                    value=val,
                    confidence=0.55,
                    reason=f"Profile value '{val}' does not cleanly match the dropdown options.",
                    suggested_options=[o.text for o in field.options if o.text][:12],
                )
            option_value = matched_opt.value or matched_opt.text

        return MatchedFieldAction(
            field_id=field.field_id,
            label=display_label,
            input_type=field.input_type,
            required=field.required,
            status="fill",
            profile_key=profile_key,
            source="profile",
            value=val,
            option_value=option_value,
            confidence=confidence,
            reason=f"Matched from verified profile field '{rule_label}'.",
            suggested_options=[o.text for o in field.options if o.text][:12],
        )

    # 6. Lower-threshold custom answer fallback
    if custom_match:
        return MatchedFieldAction(
            field_id=field.field_id,
            label=display_label,
            input_type=field.input_type,
            required=field.required,
            status="fill",
            profile_key=f"custom:{custom_match.question_key}",
            source="custom_answer",
            value=custom_match.answer_text,
            confidence=custom_conf,
            reason=f"Similar to your saved answer for '{custom_match.question_text}'.",
            suggested_options=[o.text for o in field.options if o.text][:10],
        )

    # 7. Unrecognized custom question — ask user instead of guessing!
    return MatchedFieldAction(
        field_id=field.field_id,
        label=display_label,
        input_type=field.input_type,
        required=field.required,
        status="missing",
        source="none",
        confidence=0.0,
        reason="Unrecognized question — enter your answer (you can save it for future applications).",
        suggested_options=[o.text for o in field.options if o.text][:12],
        should_save_custom_answer=True,
    )

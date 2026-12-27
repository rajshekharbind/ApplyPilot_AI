from __future__ import annotations

from typing import List

from app.schemas.profile import MissingFieldItem, ProfileCompleteness
from app.schemas.resume import StructuredProfileData


def compute_completeness(profile: StructuredProfileData) -> ProfileCompleteness:
    """Compute profile completeness and explicitly list missing resume & non-resume fields."""
    missing: List[MissingFieldItem] = []
    total = 0
    filled = 0

    def check(value: object, item: MissingFieldItem) -> None:
        nonlocal total, filled
        total += 1
        has_val = bool(value and (not isinstance(value, str) or value.strip()))
        if has_val:
            filled += 1
        else:
            missing.append(item)

    # Core resume fields
    check(
        profile.personal.full_name,
        MissingFieldItem(
            key="personal.full_name", label="Full Name", category="Personal",
            reason="Required by almost every job application.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.personal.email,
        MissingFieldItem(
            key="personal.email", label="Email Address", category="Personal",
            reason="Primary contact email for recruiter updates.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.personal.phone,
        MissingFieldItem(
            key="personal.phone", label="Phone Number", category="Personal",
            reason="Required by most application portals.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.personal.location,
        MissingFieldItem(
            key="personal.location", label="Current Location / City", category="Personal",
            reason="Used for location & remote eligibility checks.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.profiles.linkedin,
        MissingFieldItem(
            key="profiles.linkedin", label="LinkedIn URL", category="Profiles",
            reason="Frequently asked on Greenhouse, Lever, and Ashby forms.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.profiles.github,
        MissingFieldItem(
            key="profiles.github", label="GitHub URL", category="Profiles",
            reason="Commonly asked for software engineering roles.", required_for_most_jobs=False,
        ),
    )
    check(
        profile.education,
        MissingFieldItem(
            key="education", label="Education History", category="Education",
            reason="College, degree, branch, CGPA, and graduation year.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.skills.all,
        MissingFieldItem(
            key="skills.all", label="Technical Skills", category="Skills",
            reason="Used to fill skills sections and screening questions.", required_for_most_jobs=True,
        ),
    )
    check(
        profile.professional.summary,
        MissingFieldItem(
            key="professional.summary", label="Professional Summary", category="Professional",
            reason="Helpful for 'Tell us about yourself' & bio fields.", input_type="textarea",
            required_for_most_jobs=False,
        ),
    )

    # Non-resume fields (explicitly requested from the user — never guessed!)
    check(
        profile.additional.work_authorization,
        MissingFieldItem(
            key="additional.work_authorization", label="Work Authorization", category="Additional",
            reason="Not present in resumes — must be answered explicitly.",
            input_type="select",
            options=["Yes, authorized to work", "No, require authorization", "Citizen / Permanent Resident", "Student Visa (OPT/CPT)"],
            required_for_most_jobs=True,
        ),
    )
    check(
        profile.additional.requires_sponsorship,
        MissingFieldItem(
            key="additional.requires_sponsorship", label="Visa Sponsorship Required?", category="Additional",
            reason="Asked on nearly all corporate ATS portals.",
            input_type="select",
            options=["No", "Yes"],
            required_for_most_jobs=True,
        ),
    )
    check(
        profile.additional.notice_period,
        MissingFieldItem(
            key="additional.notice_period", label="Notice Period / Availability", category="Additional",
            reason="Not listed on resumes — needed for hiring timelines.",
            input_type="select",
            options=["Immediate", "15 Days", "30 Days", "60 Days", "90 Days"],
            required_for_most_jobs=True,
        ),
    )
    check(
        profile.additional.expected_salary,
        MissingFieldItem(
            key="additional.expected_salary", label="Expected Salary / CTC", category="Additional",
            reason="Never guessed from a resume — provide your target range.",
            required_for_most_jobs=True,
        ),
    )
    check(
        profile.additional.willing_to_relocate,
        MissingFieldItem(
            key="additional.willing_to_relocate", label="Willing to Relocate?", category="Additional",
            reason="Common screening question on application portals.",
            input_type="select",
            options=["Yes", "No", "Open to discussion"],
            required_for_most_jobs=False,
        ),
    )
    check(
        profile.additional.date_of_birth,
        MissingFieldItem(
            key="additional.date_of_birth", label="Date of Birth", category="Additional",
            reason="Sometimes required on campus/Indian portals — never guessed.",
            input_type="date",
            required_for_most_jobs=False,
        ),
    )

    score = int(round((filled / total) * 100)) if total else 0
    return ProfileCompleteness(
        score=score,
        filled_count=filled,
        total_tracked=total,
        missing_fields=missing,
    )

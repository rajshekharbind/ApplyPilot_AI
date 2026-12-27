from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class PersonalInfo(BaseModel):
    full_name: str = ""
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    city: str = ""
    state: str = ""
    country: str = ""
    address: str = ""
    pincode: str = ""


class ProfessionalInfo(BaseModel):
    headline: str = ""
    summary: str = ""
    experience_level: str = ""  # fresher | intern | entry | mid | senior | lead
    total_experience_years: Optional[float] = None
    current_company: str = ""
    current_title: str = ""


class EducationEntry(BaseModel):
    institution: str = ""
    degree: str = ""
    branch: str = ""
    cgpa_or_score: str = ""
    start_year: str = ""
    end_year: str = ""
    location: str = ""
    highlights: List[str] = Field(default_factory=list)


class ExperienceEntry(BaseModel):
    company: str = ""
    designation: str = ""
    start_date: str = ""
    end_date: str = ""
    location: str = ""
    employment_type: str = ""
    responsibilities: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)


class SkillsInfo(BaseModel):
    languages: List[str] = Field(default_factory=list)
    frameworks: List[str] = Field(default_factory=list)
    databases: List[str] = Field(default_factory=list)
    tools: List[str] = Field(default_factory=list)
    cloud_devops: List[str] = Field(default_factory=list)
    core_cs: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    other: List[str] = Field(default_factory=list)
    all: List[str] = Field(default_factory=list)


class ProjectEntry(BaseModel):
    name: str = ""
    description: str = ""
    technologies: List[str] = Field(default_factory=list)
    url: str = ""
    start_date: str = ""
    end_date: str = ""
    highlights: List[str] = Field(default_factory=list)


class CertificationEntry(BaseModel):
    name: str = ""
    issuer: str = ""
    issue_date: str = ""
    credential_url: str = ""


class AchievementEntry(BaseModel):
    title: str = ""
    description: str = ""
    category: str = ""
    date: str = ""
    url: str = ""


class ProfilesLinks(BaseModel):
    github: str = ""
    linkedin: str = ""
    portfolio: str = ""
    leetcode: str = ""
    codeforces: str = ""
    codechef: str = ""
    hackerrank: str = ""
    kaggle: str = ""
    twitter: str = ""
    medium: str = ""
    other_links: List[str] = Field(default_factory=list)


class AdditionalDetails(BaseModel):
    """Non-resume details that must be provided explicitly by the user (never guessed)."""

    date_of_birth: str = ""
    work_authorization: str = ""
    requires_sponsorship: str = ""
    expected_salary: str = ""
    current_salary: str = ""
    notice_period: str = ""
    willing_to_relocate: str = ""
    preferred_locations: str = ""
    availability_date: str = ""
    languages_spoken: str = ""
    gender: str = ""
    ethnicity: str = ""
    veteran_status: str = ""
    disability_status: str = ""


class StructuredProfileData(BaseModel):
    personal: PersonalInfo = Field(default_factory=PersonalInfo)
    professional: ProfessionalInfo = Field(default_factory=ProfessionalInfo)
    education: List[EducationEntry] = Field(default_factory=list)
    experience: List[ExperienceEntry] = Field(default_factory=list)
    skills: SkillsInfo = Field(default_factory=SkillsInfo)
    projects: List[ProjectEntry] = Field(default_factory=list)
    certifications: List[CertificationEntry] = Field(default_factory=list)
    achievements: List[AchievementEntry] = Field(default_factory=list)
    profiles: ProfilesLinks = Field(default_factory=ProfilesLinks)
    additional: AdditionalDetails = Field(default_factory=AdditionalDetails)


class ValidationReport(BaseModel):
    confidence_score: float = 0.0
    section_confidence: Dict[str, float] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    detected_sections: List[str] = Field(default_factory=list)
    extractor_engine: str = "deterministic"


class ResumeSummary(BaseModel):
    id: str
    filename: str
    file_ext: str
    file_size: int
    version_label: str
    is_active: bool
    parser_used: Optional[str] = None
    extraction_status: str
    created_at: str
    updated_at: str


class ResumeExtractionResponse(BaseModel):
    resume: ResumeSummary
    raw_text: str
    links_found: List[str] = Field(default_factory=list)
    sections: Dict[str, str] = Field(default_factory=dict)
    extracted_profile: StructuredProfileData
    validation: ValidationReport

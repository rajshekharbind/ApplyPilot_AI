from __future__ import annotations

from typing import Dict, List, Optional, TypedDict

from app.schemas.forms import FormFieldInput, MatchedFieldAction
from app.schemas.profile import CustomAnswerItem
from app.schemas.resume import StructuredProfileData, ValidationReport


class ResumeGraphState(TypedDict, total=False):
    file_path: str
    file_ext: str
    raw_text: str
    links_found: List[str]
    parser_used: str
    sections: Dict[str, str]
    extracted_profile: StructuredProfileData
    extractor_engine: str
    validation: ValidationReport


class FormGraphState(TypedDict, total=False):
    url: str
    page_title: str
    company: str
    job_title: str
    platform: str
    fields: List[FormFieldInput]
    profile: StructuredProfileData
    custom_answers: List[CustomAnswerItem]
    active_resume_filename: Optional[str]
    actions: List[MatchedFieldAction]

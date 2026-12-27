from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class FormOption(BaseModel):
    value: str = ""
    text: str = ""


class FormFieldInput(BaseModel):
    field_id: str  # Stable selector / synthetic id from extension
    name: str = ""
    html_id: str = ""
    label: str = ""
    placeholder: str = ""
    aria_label: str = ""
    nearby_text: str = ""
    tag: str = "input"  # input | textarea | select | radio_group | checkbox_group
    input_type: str = "text"  # text | email | tel | url | number | date | file | radio | checkbox | select-one
    required: bool = False
    max_length: Optional[int] = None
    options: List[FormOption] = Field(default_factory=list)
    current_value: str = ""
    autocomplete: str = ""
    section_title: str = ""


class FormAnalyzeRequest(BaseModel):
    url: str = ""
    page_title: str = ""
    company: str = ""
    job_title: str = ""
    fields: List[FormFieldInput] = Field(default_factory=list)


class MatchedFieldAction(BaseModel):
    field_id: str
    label: str
    input_type: str
    required: bool
    status: str  # fill | missing | uncertain | skip_sensitive | file_upload | already_filled
    profile_key: Optional[str] = None
    source: str = ""  # profile | custom_answer | resume | none
    value: Optional[str] = None
    option_value: Optional[str] = None
    confidence: float = 0.0
    reason: str = ""
    warning: Optional[str] = None
    suggested_options: List[str] = Field(default_factory=list)
    should_save_custom_answer: bool = False


class FormAnalyzeResponse(BaseModel):
    platform: str
    url: str
    job_title: str
    company: str
    total_fields: int
    matched_count: int
    missing_count: int
    uncertain_count: int
    file_upload_count: int
    already_filled_count: int
    readiness_score: int
    is_profile_verified: bool
    active_resume_filename: Optional[str] = None
    fields: List[MatchedFieldAction] = Field(default_factory=list)
    missing_required_labels: List[str] = Field(default_factory=list)
    requires_human_review: bool = True


class FillPlanResponse(BaseModel):
    platform: str
    url: str
    job_title: str
    company: str
    readiness_score: int
    is_profile_verified: bool
    active_resume_filename: Optional[str] = None
    fill_actions: List[MatchedFieldAction] = Field(default_factory=list)
    missing_fields: List[MatchedFieldAction] = Field(default_factory=list)
    skipped_fields: List[MatchedFieldAction] = Field(default_factory=list)
    review_notice: str = (
        "Please review every autofilled answer and upload your resume if prompted. "
        "ApplyPilot never submits applications automatically."
    )


class ApplicationCreateRequest(BaseModel):
    job_title: str = ""
    company: str = ""
    job_url: str
    platform: str = "generic"
    status: str = "draft_autofilled"
    fields_total: int = 0
    fields_filled: int = 0
    fields_missing: int = 0
    answers: Dict[str, Any] = Field(default_factory=dict)
    notes: str = ""
    resume_id: Optional[str] = None


class ApplicationResponse(BaseModel):
    id: str
    resume_id: Optional[str] = None
    job_title: str
    company: str
    job_url: str
    platform: str
    status: str
    fields_total: int
    fields_filled: int
    fields_missing: int
    answers: Dict[str, Any] = Field(default_factory=dict)
    notes: str
    applied_at: Optional[str] = None
    created_at: str
    updated_at: str

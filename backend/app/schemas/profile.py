from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.resume import ResumeSummary, StructuredProfileData


class CustomAnswerItem(BaseModel):
    id: Optional[str] = None
    question_key: str
    question_text: str
    answer_text: str
    category: str = "custom"
    updated_at: Optional[str] = None


class CustomAnswerUpsert(BaseModel):
    question_text: str = Field(..., min_length=1)
    answer_text: str = Field(..., min_length=1)
    category: str = "custom"
    question_key: Optional[str] = None


class MissingFieldItem(BaseModel):
    key: str
    label: str
    category: str
    reason: str
    input_type: str = "text"  # text | select | date | number | textarea
    options: List[str] = Field(default_factory=list)
    required_for_most_jobs: bool = True


class ProfileCompleteness(BaseModel):
    score: int  # 0-100
    filled_count: int
    total_tracked: int
    missing_fields: List[MissingFieldItem] = Field(default_factory=list)


class ProfileResponse(BaseModel):
    id: str
    active_resume_id: Optional[str] = None
    active_resume: Optional[ResumeSummary] = None
    is_verified: bool
    verified_at: Optional[str] = None
    profile: StructuredProfileData
    custom_answers: List[CustomAnswerItem] = Field(default_factory=list)
    completeness: ProfileCompleteness
    updated_at: Optional[str] = None


class ProfileConfirmRequest(BaseModel):
    resume_id: Optional[str] = None
    profile: StructuredProfileData
    confirm: bool = True


class ProfilePatchRequest(BaseModel):
    profile: Optional[StructuredProfileData] = None
    updates: Optional[Dict[str, Any]] = None
    is_verified: Optional[bool] = None

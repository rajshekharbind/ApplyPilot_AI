from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.database import CustomAnswerRecord, ProfileRecord, ResumeRecord
from app.profile.completeness import compute_completeness
from app.profile.normalization import normalize_profile
from app.schemas.profile import CustomAnswerItem, ProfileResponse
from app.schemas.resume import ResumeSummary, StructuredProfileData


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat() if dt else None


def resume_to_summary(rec: ResumeRecord) -> ResumeSummary:
    return ResumeSummary(
        id=rec.id,
        filename=rec.filename,
        file_ext=rec.file_ext,
        file_size=rec.file_size,
        version_label=rec.version_label,
        is_active=rec.is_active,
        parser_used=rec.parser_used,
        extraction_status=rec.extraction_status,
        created_at=_iso(rec.created_at) or "",
        updated_at=_iso(rec.updated_at) or "",
    )


def slugify_question_key(question_text: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "_", (question_text or "").lower()).strip("_")
    return clean[:120] or "custom_question"


def get_or_create_profile_record(db: Session) -> ProfileRecord:
    rec = db.query(ProfileRecord).filter(ProfileRecord.id == "default").first()
    if not rec:
        rec = ProfileRecord(
            id="default",
            is_verified=False,
            profile_json=StructuredProfileData().model_dump_json(),
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
    return rec


def load_profile_data(rec: ProfileRecord) -> StructuredProfileData:
    try:
        raw = json.loads(rec.profile_json or "{}")
        return StructuredProfileData.model_validate(raw)
    except Exception:
        return StructuredProfileData()


def get_custom_answers(db: Session) -> List[CustomAnswerItem]:
    rows = db.query(CustomAnswerRecord).order_by(CustomAnswerRecord.updated_at.desc()).all()
    return [
        CustomAnswerItem(
            id=r.id,
            question_key=r.question_key,
            question_text=r.question_text,
            answer_text=r.answer_text,
            category=r.category,
            updated_at=_iso(r.updated_at),
        )
        for r in rows
    ]


def upsert_custom_answer(
    db: Session,
    question_text: str,
    answer_text: str,
    category: str = "custom",
    question_key: Optional[str] = None,
) -> CustomAnswerItem:
    key = slugify_question_key(question_key or question_text)
    existing = db.query(CustomAnswerRecord).filter(CustomAnswerRecord.question_key == key).first()
    if existing:
        existing.question_text = question_text.strip()
        existing.answer_text = answer_text.strip()
        existing.category = category
        rec = existing
    else:
        rec = CustomAnswerRecord(
            question_key=key,
            question_text=question_text.strip(),
            answer_text=answer_text.strip(),
            category=category,
        )
        db.add(rec)
    db.commit()
    db.refresh(rec)
    return CustomAnswerItem(
        id=rec.id,
        question_key=rec.question_key,
        question_text=rec.question_text,
        answer_text=rec.answer_text,
        category=rec.category,
        updated_at=_iso(rec.updated_at),
    )


def build_profile_response(db: Session) -> ProfileResponse:
    rec = get_or_create_profile_record(db)
    data = load_profile_data(rec)
    active_resume = None
    if rec.active_resume_id:
        r = db.query(ResumeRecord).filter(ResumeRecord.id == rec.active_resume_id).first()
        if r:
            active_resume = resume_to_summary(r)
    if not active_resume:
        r = db.query(ResumeRecord).filter(ResumeRecord.is_active == True).first()  # noqa: E712
        if r:
            active_resume = resume_to_summary(r)

    return ProfileResponse(
        id=rec.id,
        active_resume_id=active_resume.id if active_resume else rec.active_resume_id,
        active_resume=active_resume,
        is_verified=rec.is_verified,
        verified_at=_iso(rec.verified_at),
        profile=data,
        custom_answers=get_custom_answers(db),
        completeness=compute_completeness(data),
        updated_at=_iso(rec.updated_at),
    )


def confirm_profile(
    db: Session,
    profile_data: StructuredProfileData,
    resume_id: Optional[str] = None,
    confirm: bool = True,
) -> ProfileResponse:
    rec = get_or_create_profile_record(db)
    existing = load_profile_data(rec)
    normalized = normalize_profile(profile_data)

    # Preserve previously entered additional details if user left them blank during resume confirmation
    for field_name in type(normalized.additional).model_fields:
        new_val = getattr(normalized.additional, field_name)
        old_val = getattr(existing.additional, field_name)
        if not new_val and old_val:
            setattr(normalized.additional, field_name, old_val)

    rec.profile_json = normalized.model_dump_json()
    rec.is_verified = confirm
    if confirm:
        rec.verified_at = datetime.now(timezone.utc)

    if resume_id:
        target = db.query(ResumeRecord).filter(ResumeRecord.id == resume_id).first()
        if target:
            db.query(ResumeRecord).update({ResumeRecord.is_active: False})
            target.is_active = True
            target.extraction_status = "confirmed" if confirm else "extracted"
            rec.active_resume_id = target.id

    db.commit()
    db.refresh(rec)
    return build_profile_response(db)


def apply_dotted_updates(profile: StructuredProfileData, updates: Dict[str, Any]) -> StructuredProfileData:
    """Safely update nested profile fields using dotted keys like 'additional.expected_salary'."""
    dumped = profile.model_dump()
    for dotted_key, val in updates.items():
        parts = dotted_key.split(".")
        cursor: Any = dumped
        valid = True
        for p in parts[:-1]:
            if isinstance(cursor, dict) and p in cursor:
                cursor = cursor[p]
            else:
                valid = False
                break
        if valid and isinstance(cursor, dict) and parts[-1] in cursor:
            cursor[parts[-1]] = val
    return StructuredProfileData.model_validate(dumped)


def patch_profile(
    db: Session,
    profile_data: Optional[StructuredProfileData] = None,
    updates: Optional[Dict[str, Any]] = None,
    is_verified: Optional[bool] = None,
) -> ProfileResponse:
    rec = get_or_create_profile_record(db)
    current = load_profile_data(rec)

    if profile_data is not None:
        current = profile_data
    if updates:
        current = apply_dotted_updates(current, updates)

    normalized = normalize_profile(current)
    rec.profile_json = normalized.model_dump_json()
    if is_verified is not None:
        rec.is_verified = is_verified
        if is_verified:
            rec.verified_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(rec)
    return build_profile_response(db)

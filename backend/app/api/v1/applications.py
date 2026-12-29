from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import ApplicationRecord, get_db
from app.core.security import verify_api_key
from app.profile.profile_service import get_or_create_profile_record
from app.schemas.forms import ApplicationCreateRequest, ApplicationResponse

router = APIRouter(prefix="/applications", tags=["Applications"], dependencies=[Depends(verify_api_key)])


def _to_response(rec: ApplicationRecord) -> ApplicationResponse:
    try:
        answers = json.loads(rec.answers_json or "{}")
    except Exception:
        answers = {}
    return ApplicationResponse(
        id=rec.id,
        resume_id=rec.resume_id,
        job_title=rec.job_title or "",
        company=rec.company or "",
        job_url=rec.job_url,
        platform=rec.platform,
        status=rec.status,
        fields_total=rec.fields_total,
        fields_filled=rec.fields_filled,
        fields_missing=rec.fields_missing,
        answers=answers,
        notes=rec.notes or "",
        applied_at=rec.applied_at.isoformat() if rec.applied_at else None,
        created_at=rec.created_at.isoformat(),
        updated_at=rec.updated_at.isoformat(),
    )


@router.get("", response_model=List[ApplicationResponse])
def list_applications(db: Session = Depends(get_db)) -> List[ApplicationResponse]:
    rows = db.query(ApplicationRecord).order_by(ApplicationRecord.created_at.desc()).all()
    return [_to_response(r) for r in rows]


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
def save_application(
    payload: ApplicationCreateRequest,
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    profile_rec = get_or_create_profile_record(db)

    # Upsert existing draft row for the same job_url to avoid duplicates on repeat autofills
    existing = (
        db.query(ApplicationRecord)
        .filter(
            ApplicationRecord.job_url == payload.job_url,
            ApplicationRecord.status == "draft_autofilled",
        )
        .first()
    )
    if existing and payload.status == "draft_autofilled":
        existing.resume_id = payload.resume_id or profile_rec.active_resume_id or existing.resume_id
        existing.job_title = payload.job_title or existing.job_title
        existing.company = payload.company or existing.company
        existing.platform = payload.platform or existing.platform
        existing.fields_total = payload.fields_total
        existing.fields_filled = payload.fields_filled
        existing.fields_missing = payload.fields_missing
        existing.answers_json = json.dumps(payload.answers)
        if payload.notes:
            existing.notes = payload.notes
        rec = existing
    else:
        rec = ApplicationRecord(
            resume_id=payload.resume_id or profile_rec.active_resume_id,
            job_title=payload.job_title,
            company=payload.company,
            job_url=payload.job_url,
            platform=payload.platform,
            status=payload.status,
            fields_total=payload.fields_total,
            fields_filled=payload.fields_filled,
            fields_missing=payload.fields_missing,
            answers_json=json.dumps(payload.answers),
            notes=payload.notes,
            applied_at=datetime.now(timezone.utc) if payload.status == "submitted" else None,
        )
        db.add(rec)

    db.commit()
    db.refresh(rec)
    return _to_response(rec)


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def update_application_status(
    application_id: str,
    new_status: str,
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    rec = db.query(ApplicationRecord).filter(ApplicationRecord.id == application_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    rec.status = new_status
    if new_status == "submitted" and not rec.applied_at:
        rec.applied_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    return _to_response(rec)


@router.delete("/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(application_id: str, db: Session = Depends(get_db)) -> None:
    rec = db.query(ApplicationRecord).filter(ApplicationRecord.id == application_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    db.delete(rec)
    db.commit()

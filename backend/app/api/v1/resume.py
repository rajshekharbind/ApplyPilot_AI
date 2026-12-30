from __future__ import annotations

import json
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.resume_graph import run_resume_extraction_graph
from app.core.database import ResumeRecord, get_db, new_id
from app.core.security import validate_upload_file, verify_api_key
from app.profile.profile_service import get_or_create_profile_record, resume_to_summary
from app.resume.upload import restore_from_supabase_if_missing, save_resume_bytes
from app.schemas.resume import (
    ResumeExtractionResponse,
    ResumeSummary,
    StructuredProfileData,
    ValidationReport,
)

router = APIRouter(prefix="/resumes", tags=["Resumes"], dependencies=[Depends(verify_api_key)])


def _run_and_persist_extraction(db: Session, rec: ResumeRecord) -> ResumeExtractionResponse:
    file_path = restore_from_supabase_if_missing(rec.storage_path)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored resume file was not found on disk or in cloud storage.",
        )

    state = run_resume_extraction_graph(str(file_path), rec.file_ext)
    raw_text = state.get("raw_text", "")
    links_found = state.get("links_found", [])
    sections = state.get("sections", {})
    extracted_profile: StructuredProfileData = state["extracted_profile"]
    validation: ValidationReport = state["validation"]
    parser_used = state.get("parser_used", "unknown")

    payload = {
        "raw_text": raw_text,
        "links_found": links_found,
        "sections": sections,
        "extracted_profile": extracted_profile.model_dump(),
        "validation": validation.model_dump(),
    }

    rec.raw_text = raw_text
    rec.parser_used = parser_used
    rec.extraction_status = "extracted"
    rec.extraction_json = json.dumps(payload)
    db.commit()
    db.refresh(rec)

    return ResumeExtractionResponse(
        resume=resume_to_summary(rec),
        raw_text=raw_text,
        links_found=links_found,
        sections=sections,
        extracted_profile=extracted_profile,
        validation=validation,
    )


@router.get("", response_model=List[ResumeSummary])
def list_resumes(db: Session = Depends(get_db)) -> List[ResumeSummary]:
    rows = db.query(ResumeRecord).order_by(ResumeRecord.created_at.desc()).all()
    return [resume_to_summary(r) for r in rows]


@router.post("/upload", response_model=ResumeSummary, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    auto_extract: bool = False,
    db: Session = Depends(get_db),
) -> ResumeSummary:
    data = await file.read()
    ext = validate_upload_file(file.filename or "", file.content_type, len(data))

    resume_id = new_id()
    try:
        storage_path, sha256 = save_resume_bytes(resume_id, file.filename or f"resume{ext}", data)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Resume storage error: {exc}",
        ) from exc

    try:
        count = db.query(ResumeRecord).count()
        version_label = f"v{count + 1}"

        # Make the newly uploaded resume active if it's the first one
        is_active = count == 0
        rec = ResumeRecord(
            id=resume_id,
            filename=Path(file.filename or f"resume{ext}").name,
            file_ext=ext,
            file_size=len(data),
            sha256=sha256,
            storage_path=storage_path,
            version_label=version_label,
            is_active=is_active,
            extraction_status="uploaded",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)

        if is_active:
            profile_rec = get_or_create_profile_record(db)
            profile_rec.active_resume_id = rec.id
            db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error saving resume record: {exc}",
        ) from exc

    if auto_extract:
        try:
            _run_and_persist_extraction(db, rec)
        except HTTPException:
            raise
        except Exception as exc:
            rec.extraction_status = "failed"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Resume uploaded, but extraction failed: {exc}",
            ) from exc

    return resume_to_summary(rec)


@router.post("/{resume_id}/extract", response_model=ResumeExtractionResponse)
def extract_resume(resume_id: str, db: Session = Depends(get_db)) -> ResumeExtractionResponse:
    rec = db.query(ResumeRecord).filter(ResumeRecord.id == resume_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    try:
        return _run_and_persist_extraction(db, rec)
    except HTTPException:
        raise
    except Exception as exc:
        rec.extraction_status = "failed"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to extract resume: {exc}",
        ) from exc


@router.get("/{resume_id}/extraction", response_model=ResumeExtractionResponse)
def get_resume_extraction(resume_id: str, db: Session = Depends(get_db)) -> ResumeExtractionResponse:
    rec = db.query(ResumeRecord).filter(ResumeRecord.id == resume_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    if not rec.extraction_json:
        return _run_and_persist_extraction(db, rec)

    payload = json.loads(rec.extraction_json)
    return ResumeExtractionResponse(
        resume=resume_to_summary(rec),
        raw_text=payload.get("raw_text", ""),
        links_found=payload.get("links_found", []),
        sections=payload.get("sections", {}),
        extracted_profile=StructuredProfileData.model_validate(payload.get("extracted_profile", {})),
        validation=ValidationReport.model_validate(payload.get("validation", {})),
    )


@router.get("/{resume_id}/file")
def get_resume_file(resume_id: str, db: Session = Depends(get_db)):
    rec = db.query(ResumeRecord).filter(ResumeRecord.id == resume_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    path = restore_from_supabase_if_missing(rec.storage_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume file missing.")
    media = (
        "application/pdf"
        if rec.file_ext == ".pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path, media_type=media, filename=rec.filename, headers={"Content-Disposition": f'inline; filename="{rec.filename}"'})


@router.patch("/{resume_id}/activate", response_model=ResumeSummary)
def activate_resume(resume_id: str, db: Session = Depends(get_db)) -> ResumeSummary:
    rec = db.query(ResumeRecord).filter(ResumeRecord.id == resume_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    db.query(ResumeRecord).update({ResumeRecord.is_active: False})
    rec.is_active = True
    profile_rec = get_or_create_profile_record(db)
    profile_rec.active_resume_id = rec.id
    db.commit()
    db.refresh(rec)
    return resume_to_summary(rec)


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: str, db: Session = Depends(get_db)) -> None:
    rec = db.query(ResumeRecord).filter(ResumeRecord.id == resume_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found.")
    was_active = rec.is_active
    path = Path(rec.storage_path)
    db.delete(rec)
    db.commit()
    if path.exists():
        try:
            path.unlink()
        except Exception:
            pass
    if was_active:
        latest = db.query(ResumeRecord).order_by(ResumeRecord.created_at.desc()).first()
        profile_rec = get_or_create_profile_record(db)
        if latest:
            latest.is_active = True
            profile_rec.active_resume_id = latest.id
        else:
            profile_rec.active_resume_id = None
        db.commit()

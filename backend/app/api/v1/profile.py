from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import CustomAnswerRecord, get_db
from app.core.security import verify_api_key
from app.profile.completeness import compute_completeness
from app.profile.profile_service import (
    build_profile_response,
    confirm_profile,
    get_custom_answers,
    get_or_create_profile_record,
    load_profile_data,
    patch_profile,
    upsert_custom_answer,
)
from app.schemas.profile import (
    CustomAnswerItem,
    CustomAnswerUpsert,
    ProfileCompleteness,
    ProfileConfirmRequest,
    ProfilePatchRequest,
    ProfileResponse,
)

router = APIRouter(prefix="/profile", tags=["Profile"], dependencies=[Depends(verify_api_key)])


@router.get("", response_model=ProfileResponse)
def get_profile(db: Session = Depends(get_db)) -> ProfileResponse:
    return build_profile_response(db)


@router.patch("/confirm", response_model=ProfileResponse)
def confirm_extracted_profile(
    payload: ProfileConfirmRequest,
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return confirm_profile(
        db=db,
        profile_data=payload.profile,
        resume_id=payload.resume_id,
        confirm=payload.confirm,
    )


@router.patch("", response_model=ProfileResponse)
def edit_profile(
    payload: ProfilePatchRequest,
    db: Session = Depends(get_db),
) -> ProfileResponse:
    return patch_profile(
        db=db,
        profile_data=payload.profile,
        updates=payload.updates,
        is_verified=payload.is_verified,
    )


@router.get("/missing", response_model=ProfileCompleteness)
def get_missing_profile_fields(db: Session = Depends(get_db)) -> ProfileCompleteness:
    rec = get_or_create_profile_record(db)
    data = load_profile_data(rec)
    return compute_completeness(data)


@router.get("/custom-answers", response_model=List[CustomAnswerItem])
def list_custom_answers(db: Session = Depends(get_db)) -> List[CustomAnswerItem]:
    return get_custom_answers(db)


@router.post("/custom-answers", response_model=CustomAnswerItem, status_code=status.HTTP_201_CREATED)
def save_custom_answer(
    payload: CustomAnswerUpsert,
    db: Session = Depends(get_db),
) -> CustomAnswerItem:
    return upsert_custom_answer(
        db=db,
        question_text=payload.question_text,
        answer_text=payload.answer_text,
        category=payload.category,
        question_key=payload.question_key,
    )


@router.delete("/custom-answers/{answer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_custom_answer(answer_id: str, db: Session = Depends(get_db)) -> None:
    rec = db.query(CustomAnswerRecord).filter(CustomAnswerRecord.id == answer_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom answer not found.")
    db.delete(rec)
    db.commit()

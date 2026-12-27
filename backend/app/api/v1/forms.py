from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.form_graph import run_form_intelligence_graph
from app.core.database import ResumeRecord, get_db
from app.core.security import verify_api_key
from app.forms.autofill_plan import build_analyze_response, build_fill_plan
from app.profile.profile_service import (
    get_custom_answers,
    get_or_create_profile_record,
    load_profile_data,
)
from app.schemas.forms import (
    FillPlanResponse,
    FormAnalyzeRequest,
    FormAnalyzeResponse,
)

router = APIRouter(prefix="/forms", tags=["Forms"], dependencies=[Depends(verify_api_key)])


def _analyze_internal(payload: FormAnalyzeRequest, db: Session) -> FormAnalyzeResponse:
    profile_rec = get_or_create_profile_record(db)
    profile_data = load_profile_data(profile_rec)
    custom_answers = get_custom_answers(db)

    active_resume_filename = None
    if profile_rec.active_resume_id:
        r = db.query(ResumeRecord).filter(ResumeRecord.id == profile_rec.active_resume_id).first()
        if r:
            active_resume_filename = r.filename
    if not active_resume_filename:
        r = db.query(ResumeRecord).filter(ResumeRecord.is_active == True).first()  # noqa: E712
        if r:
            active_resume_filename = r.filename

    state = run_form_intelligence_graph(
        url=payload.url,
        page_title=payload.page_title,
        company=payload.company,
        job_title=payload.job_title,
        fields=payload.fields,
        profile=profile_data,
        custom_answers=custom_answers,
        active_resume_filename=active_resume_filename,
    )

    return build_analyze_response(
        platform=state.get("platform", "generic"),
        url=payload.url,
        job_title=payload.job_title or payload.page_title,
        company=payload.company,
        actions=state.get("actions", []),
        is_profile_verified=profile_rec.is_verified,
        active_resume_filename=active_resume_filename,
    )


@router.post("/analyze", response_model=FormAnalyzeResponse)
def analyze_form(
    payload: FormAnalyzeRequest,
    db: Session = Depends(get_db),
) -> FormAnalyzeResponse:
    return _analyze_internal(payload, db)


@router.post("/fill-plan", response_model=FillPlanResponse)
def generate_fill_plan(
    payload: FormAnalyzeRequest,
    db: Session = Depends(get_db),
) -> FillPlanResponse:
    analysis = _analyze_internal(payload, db)
    return build_fill_plan(analysis)

from __future__ import annotations

from typing import List

from app.schemas.forms import (
    FillPlanResponse,
    FormAnalyzeResponse,
    MatchedFieldAction,
)


def build_analyze_response(
    platform: str,
    url: str,
    job_title: str,
    company: str,
    actions: List[MatchedFieldAction],
    is_profile_verified: bool,
    active_resume_filename: str | None,
) -> FormAnalyzeResponse:
    matched_count = sum(1 for a in actions if a.status == "fill")
    missing_count = sum(1 for a in actions if a.status == "missing")
    uncertain_count = sum(1 for a in actions if a.status == "uncertain")
    file_upload_count = sum(1 for a in actions if a.status == "file_upload")
    already_filled_count = sum(1 for a in actions if a.status == "already_filled")

    fillable_total = sum(1 for a in actions if a.status not in ("skip_sensitive", "file_upload"))
    ready = matched_count + already_filled_count
    readiness = int(round((ready / fillable_total) * 100)) if fillable_total else 100

    missing_required = [
        a.label for a in actions if a.required and a.status in ("missing", "uncertain")
    ]

    return FormAnalyzeResponse(
        platform=platform,
        url=url,
        job_title=job_title,
        company=company,
        total_fields=len(actions),
        matched_count=matched_count,
        missing_count=missing_count,
        uncertain_count=uncertain_count,
        file_upload_count=file_upload_count,
        already_filled_count=already_filled_count,
        readiness_score=readiness,
        is_profile_verified=is_profile_verified,
        active_resume_filename=active_resume_filename,
        fields=actions,
        missing_required_labels=missing_required,
        requires_human_review=True,
    )


def build_fill_plan(analysis: FormAnalyzeResponse) -> FillPlanResponse:
    fill_actions = [a for a in analysis.fields if a.status == "fill"]
    missing_fields = [a for a in analysis.fields if a.status in ("missing", "uncertain")]
    skipped_fields = [a for a in analysis.fields if a.status in ("skip_sensitive", "file_upload", "already_filled")]

    return FillPlanResponse(
        platform=analysis.platform,
        url=analysis.url,
        job_title=analysis.job_title,
        company=analysis.company,
        readiness_score=analysis.readiness_score,
        is_profile_verified=analysis.is_profile_verified,
        active_resume_filename=analysis.active_resume_filename,
        fill_actions=fill_actions,
        missing_fields=missing_fields,
        skipped_fields=skipped_fields,
    )

from __future__ import annotations

from typing import List, Optional

from app.agents.state import FormGraphState
from app.forms.detector import detect_platform
from app.forms.matcher import match_field_to_profile
from app.forms.validator import validate_fill_actions
from app.schemas.forms import FormFieldInput
from app.schemas.profile import CustomAnswerItem
from app.schemas.resume import StructuredProfileData


def node_detect_platform(state: FormGraphState) -> FormGraphState:
    platform = detect_platform(state.get("url", ""), state.get("page_title", ""))
    return {"platform": platform}


def node_match_fields(state: FormGraphState) -> FormGraphState:
    profile = state["profile"]
    custom_answers = state.get("custom_answers", [])
    resume_name = state.get("active_resume_filename")
    actions = [
        match_field_to_profile(field, profile, custom_answers, resume_name)
        for field in state.get("fields", [])
    ]
    return {"actions": actions}


def node_validate_actions(state: FormGraphState) -> FormGraphState:
    validated = validate_fill_actions(
        state.get("fields", []),
        state.get("actions", []),
    )
    return {"actions": validated}


def _build_graph():
    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(FormGraphState)
        graph.add_node("detect_platform", node_detect_platform)
        graph.add_node("match_fields", node_match_fields)
        graph.add_node("validate_actions", node_validate_actions)

        graph.set_entry_point("detect_platform")
        graph.add_edge("detect_platform", "match_fields")
        graph.add_edge("match_fields", "validate_actions")
        graph.add_edge("validate_actions", END)
        return graph.compile()
    except Exception:
        return None


_COMPILED_FORM_GRAPH = _build_graph()


def run_form_intelligence_graph(
    url: str,
    page_title: str,
    company: str,
    job_title: str,
    fields: List[FormFieldInput],
    profile: StructuredProfileData,
    custom_answers: List[CustomAnswerItem],
    active_resume_filename: Optional[str] = None,
) -> FormGraphState:
    initial: FormGraphState = {
        "url": url,
        "page_title": page_title,
        "company": company,
        "job_title": job_title,
        "fields": fields,
        "profile": profile,
        "custom_answers": custom_answers,
        "active_resume_filename": active_resume_filename,
    }
    if _COMPILED_FORM_GRAPH is not None:
        return _COMPILED_FORM_GRAPH.invoke(initial)

    state: FormGraphState = dict(initial)
    for fn in (node_detect_platform, node_match_fields, node_validate_actions):
        state.update(fn(state))
    return state

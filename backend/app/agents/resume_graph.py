from __future__ import annotations

from pathlib import Path

from app.agents.state import ResumeGraphState
from app.profile.normalization import normalize_profile
from app.resume.docx_parser import parse_docx
from app.resume.extractor import extract_structured_profile
from app.resume.pdf_parser import parse_pdf
from app.resume.section_detector import detect_sections
from app.resume.validator import validate_extracted_profile


def node_extract_document(state: ResumeGraphState) -> ResumeGraphState:
    path = Path(state["file_path"])
    ext = state["file_ext"].lower()
    if ext == ".pdf":
        raw_text, links, parser_used = parse_pdf(path)
    elif ext == ".docx":
        raw_text, links, parser_used = parse_docx(path)
    else:
        raise ValueError(f"Unsupported extension: {ext}")
    return {"raw_text": raw_text, "links_found": links, "parser_used": parser_used}


def node_detect_sections(state: ResumeGraphState) -> ResumeGraphState:
    sections = detect_sections(state.get("raw_text", ""))
    return {"sections": sections}


def node_extract_structured(state: ResumeGraphState) -> ResumeGraphState:
    profile, all_links, engine = extract_structured_profile(
        raw_text=state.get("raw_text", ""),
        sections=state.get("sections", {}),
        embedded_links=state.get("links_found", []),
    )
    return {
        "extracted_profile": profile,
        "links_found": all_links,
        "extractor_engine": engine,
    }


def node_normalize(state: ResumeGraphState) -> ResumeGraphState:
    normalized = normalize_profile(state["extracted_profile"])
    return {"extracted_profile": normalized}


def node_validate(state: ResumeGraphState) -> ResumeGraphState:
    report = validate_extracted_profile(
        profile=state["extracted_profile"],
        detected_sections=list(state.get("sections", {}).keys()),
        extractor_engine=state.get("extractor_engine", "deterministic"),
    )
    return {"validation": report}


def _build_graph():
    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(ResumeGraphState)
        graph.add_node("extract_document", node_extract_document)
        graph.add_node("detect_sections", node_detect_sections)
        graph.add_node("extract_structured", node_extract_structured)
        graph.add_node("normalize", node_normalize)
        graph.add_node("validate", node_validate)

        graph.set_entry_point("extract_document")
        graph.add_edge("extract_document", "detect_sections")
        graph.add_edge("detect_sections", "extract_structured")
        graph.add_edge("extract_structured", "normalize")
        graph.add_edge("normalize", "validate")
        graph.add_edge("validate", END)
        return graph.compile()
    except Exception:
        return None


_COMPILED_RESUME_GRAPH = _build_graph()


def run_resume_extraction_graph(file_path: str, file_ext: str) -> ResumeGraphState:
    """Execute the LangGraph resume extraction pipeline (with direct fallback)."""
    initial: ResumeGraphState = {"file_path": file_path, "file_ext": file_ext}
    if _COMPILED_RESUME_GRAPH is not None:
        return _COMPILED_RESUME_GRAPH.invoke(initial)

    state: ResumeGraphState = dict(initial)
    for fn in (
        node_extract_document,
        node_detect_sections,
        node_extract_structured,
        node_normalize,
        node_validate,
    ):
        state.update(fn(state))
    return state

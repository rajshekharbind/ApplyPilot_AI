from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from docx import Document
from docx.oxml.ns import qn


def _dedupe_links(links: List[str]) -> List[str]:
    seen = set()
    out = []
    for raw in links:
        link = (raw or "").strip().rstrip(".,;)")
        if not link:
            continue
        key = link.lower()
        if key not in seen:
            seen.add(key)
            out.append(link)
    return out


def _extract_hyperlinks(doc: Document) -> List[str]:
    links: List[str] = []
    try:
        rels = doc.part.rels
        for rel in rels.values():
            if "hyperlink" in (rel.reltype or "").lower() and rel._target:
                target = str(rel._target).strip()
                if target.startswith(("http://", "https://", "mailto:", "www.")):
                    links.append(target)
    except Exception:
        pass
    # Also scan paragraphs' XML for any embedded relationship ids
    try:
        for rel_el in doc.element.iter(qn("w:hyperlink")):
            rid = rel_el.get(qn("r:id"))
            if rid and rid in doc.part.rels:
                target = str(doc.part.rels[rid]._target or "").strip()
                if target:
                    links.append(target)
    except Exception:
        pass
    return _dedupe_links(links)


def parse_docx(file_path: Path) -> Tuple[str, List[str], str]:
    """Extract paragraphs, headers/footers, table cells, and embedded hyperlinks from DOCX."""
    doc = Document(str(file_path))
    lines: List[str] = []

    # Headers & footers sometimes contain name/email/phone
    for section in doc.sections:
        for container in (section.header, section.footer):
            if container:
                for p in container.paragraphs:
                    txt = p.text.strip()
                    if txt:
                        lines.append(txt)

    # Body paragraphs
    for p in doc.paragraphs:
        txt = p.text.strip()
        if txt:
            lines.append(txt)

    # Table cells (two-column resumes frequently use tables)
    for table in doc.tables:
        for row in table.rows:
            cells_text = []
            seen_tc = set()
            for cell in row.cells:
                if cell._tc in seen_tc:
                    continue
                seen_tc.add(cell._tc)
                t = " | ".join(
                    part.strip() for part in cell.text.splitlines() if part.strip()
                )
                if t:
                    cells_text.append(t)
            if cells_text:
                lines.append(" | ".join(cells_text))

    links = _extract_hyperlinks(doc)
    return "\n".join(lines).strip(), links, "python-docx"

from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from app.resume.ocr import ocr_pdf_bytes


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


def _extract_with_pymupdf(file_path: Path) -> Tuple[str, List[str], str]:
    import fitz  # type: ignore

    pages_text: List[str] = []
    links: List[str] = []
    with fitz.open(str(file_path)) as doc:
        for page in doc:
            pages_text.append(page.get_text("text") or "")
            for link in page.get_links() or []:
                uri = link.get("uri")
                if uri:
                    links.append(uri)
    return "\n".join(pages_text).strip(), _dedupe_links(links), "pymupdf"


def _extract_with_pdfplumber(file_path: Path) -> Tuple[str, List[str], str]:
    import pdfplumber

    pages_text: List[str] = []
    links: List[str] = []
    with pdfplumber.open(str(file_path)) as pdf:
        for page in pdf.pages:
            txt = page.extract_text(x_tolerance=2, y_tolerance=3) or ""
            if txt.strip():
                pages_text.append(txt)
            for hlink in getattr(page, "hyperlinks", None) or []:
                uri = hlink.get("uri")
                if uri:
                    links.append(uri)
            # Also inspect raw annotations for URIs
            for annot in getattr(page, "annots", None) or []:
                uri = annot.get("uri")
                if not uri and isinstance(annot.get("data"), dict):
                    action = annot["data"].get("A")
                    if isinstance(action, dict):
                        raw_uri = action.get("URI")
                        if isinstance(raw_uri, bytes):
                            uri = raw_uri.decode("utf-8", errors="ignore")
                        elif isinstance(raw_uri, str):
                            uri = raw_uri
                if uri:
                    links.append(str(uri))
    return "\n".join(pages_text).strip(), _dedupe_links(links), "pdfplumber"


def _extract_with_pypdf(file_path: Path) -> Tuple[str, List[str], str]:
    from pypdf import PdfReader

    reader = PdfReader(str(file_path))
    pages_text: List[str] = []
    links: List[str] = []
    for page in reader.pages:
        txt = page.extract_text() or ""
        if txt.strip():
            pages_text.append(txt)
        annots = page.get("/Annots")
        if annots:
            for annot_ref in annots:
                try:
                    annot = annot_ref.get_object()
                    action = annot.get("/A")
                    if action and "/URI" in action:
                        links.append(str(action["/URI"]))
                except Exception:
                    continue
    return "\n".join(pages_text).strip(), _dedupe_links(links), "pypdf"


def parse_pdf(file_path: Path) -> Tuple[str, List[str], str]:
    """Extract text and hyperlinks from a PDF using PyMuPDF -> pdfplumber -> pypdf -> OCR."""
    errors: List[str] = []
    best_text = ""
    best_links: List[str] = []
    best_engine = "none"

    for extractor in (_extract_with_pymupdf, _extract_with_pdfplumber, _extract_with_pypdf):
        try:
            text, links, engine = extractor(file_path)
            if len(links) > len(best_links):
                best_links = _dedupe_links(best_links + links)
            if len(text.strip()) > len(best_text.strip()):
                best_text = text
                best_engine = engine
            if len(best_text.strip()) >= 120 and best_links:
                break
        except ImportError:
            continue
        except Exception as exc:
            errors.append(f"{extractor.__name__}: {exc}")

    # Fallback OCR if text is suspiciously empty (likely a scanned image PDF)
    if len(best_text.strip()) < 60:
        ocr_text = ocr_pdf_bytes(file_path.read_bytes())
        if len(ocr_text.strip()) > len(best_text.strip()):
            best_text = ocr_text
            best_engine = "tesseract_ocr"

    if not best_text.strip() and errors:
        raise RuntimeError("PDF extraction failed: " + "; ".join(errors))

    return best_text.strip(), _dedupe_links(best_links), best_engine

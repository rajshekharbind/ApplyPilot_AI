from __future__ import annotations

import io
from typing import List


def ocr_image_bytes(image_bytes: bytes) -> str:
    """Run Tesseract OCR on image bytes if pytesseract and the Tesseract binary are available."""
    try:
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(image_bytes))
        return (pytesseract.image_to_string(img) or "").strip()
    except Exception:
        return ""


def ocr_pdf_bytes(pdf_bytes: bytes, max_pages: int = 4) -> str:
    """Attempt OCR on scanned PDF pages using PyMuPDF rendering + Tesseract."""
    try:
        import fitz  # type: ignore
        import pytesseract
        from PIL import Image
    except Exception:
        return ""

    texts: List[str] = []
    try:
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            for idx, page in enumerate(doc):
                if idx >= max_pages:
                    break
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                txt = (pytesseract.image_to_string(img) or "").strip()
                if txt:
                    texts.append(txt)
    except Exception:
        return ""
    return "\n".join(texts).strip()

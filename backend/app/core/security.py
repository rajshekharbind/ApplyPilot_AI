from __future__ import annotations

import hmac
from pathlib import Path
from typing import Optional

from fastapi import Header, HTTPException, status

from app.core.config import settings

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",
    "",
}


def validate_upload_file(filename: str, content_type: Optional[str], size_bytes: int) -> str:
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext or 'unknown'}'. Please upload a PDF or DOCX resume.",
        )
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if size_bytes <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.max_upload_mb} MB limit.",
        )
    if content_type and content_type.lower() not in ALLOWED_CONTENT_TYPES:
        # Allow minor browser mime quirks if extension is valid, reject obvious non-docs
        if not any(tok in content_type.lower() for tok in ("pdf", "word", "officedocument", "zip")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unexpected content type '{content_type}'.",
            )
    return ext


def verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Optional API key check for non-local deployments."""
    if not settings.api_key:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )

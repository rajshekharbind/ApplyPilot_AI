from __future__ import annotations

import hashlib
import mimetypes
import re
from pathlib import Path
from typing import Dict, Tuple

import httpx

from app.core.config import settings


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return name or "resume.pdf"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _guess_mime(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return "application/pdf"
    if ext == ".docx":
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


def _supabase_headers(content_type: str | None = None) -> Dict[str, str]:
    key = settings.supabase_service_role_key.strip()
    headers: Dict[str, str] = {"apikey": key}
    # Legacy Supabase JWT service_role keys require Authorization: Bearer;
    # newer sb_secret_ keys authenticate directly via apikey.
    if key.startswith("eyJ") or not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def _create_supabase_bucket_if_missing(client: httpx.Client) -> None:
    url = f"{settings.supabase_url.rstrip('/')}/storage/v1/bucket"
    headers = _supabase_headers("application/json")
    payload = {
        "id": settings.supabase_bucket,
        "name": settings.supabase_bucket,
        "public": False,
    }
    client.post(url, json=payload, headers=headers)


def save_resume_bytes(resume_id: str, filename: str, data: bytes) -> Tuple[str, str]:
    """Save resume bytes locally (or to Supabase private Storage when configured)."""
    safe_name = sanitize_filename(filename)
    sha256 = compute_sha256(data)
    settings.ensure_dirs()
    local_path = settings.upload_dir / f"{resume_id}_{safe_name}"

    if (
        settings.storage_mode == "supabase"
        and settings.supabase_url
        and settings.supabase_service_role_key
    ):
        object_path = f"default/{resume_id}_{safe_name}"
        base = settings.supabase_url.rstrip("/")
        url = f"{base}/storage/v1/object/{settings.supabase_bucket}/{object_path}"
        headers = _supabase_headers(_guess_mime(safe_name))
        headers["x-upsert"] = "true"

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, content=data, headers=headers)
                # Auto-create private bucket once if it does not exist yet
                if resp.status_code in (400, 404) and "bucket" in resp.text.lower() and "not found" in resp.text.lower():
                    _create_supabase_bucket_if_missing(client)
                    resp = client.post(url, content=data, headers=headers)
                if resp.status_code >= 400:
                    raise RuntimeError(
                        f"Supabase Storage upload failed ({resp.status_code}): {resp.text[:300]}"
                    )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Supabase Storage connection error: {exc}") from exc

        local_path.write_bytes(data)
        return str(local_path), sha256

    if settings.storage_mode == "supabase":
        raise RuntimeError(
            "STORAGE_MODE=supabase requires both SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY "
            "(or SUPABASE_SECRET_KEY) to be set."
        )

    local_path.write_bytes(data)
    return str(local_path), sha256


def restore_from_supabase_if_missing(storage_path: str) -> Path:
    """Ensure local cached resume exists, re-downloading from Supabase Storage if container restarted."""
    path = Path(storage_path)
    if path.exists():
        return path

    if (
        settings.storage_mode == "supabase"
        and settings.supabase_url
        and settings.supabase_service_role_key
    ):
        object_path = f"default/{path.name}"
        url = (
            f"{settings.supabase_url.rstrip('/')}/storage/v1/object/"
            f"{settings.supabase_bucket}/{object_path}"
        )
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url, headers=_supabase_headers())
                if resp.status_code == 200:
                    settings.ensure_dirs()
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(resp.content)
                    return path
        except Exception:
            pass
    return path

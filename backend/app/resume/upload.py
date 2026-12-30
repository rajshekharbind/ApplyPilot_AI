from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Tuple

import httpx

from app.core.config import settings


def sanitize_filename(filename: str) -> str:
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return name or "resume.pdf"


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_resume_bytes(resume_id: str, filename: str, data: bytes) -> Tuple[str, str]:
    """Save resume bytes locally (or to Supabase private Storage when configured)."""
    safe_name = sanitize_filename(filename)
    sha256 = compute_sha256(data)

    if (
        settings.storage_mode == "supabase"
        and settings.supabase_url
        and settings.supabase_service_role_key
    ):
        object_path = f"default/{resume_id}_{safe_name}"
        url = (
            f"{settings.supabase_url.rstrip('/')}/storage/v1/object/"
            f"{settings.supabase_bucket}/{object_path}"
        )
        headers = {
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "apikey": settings.supabase_service_role_key,
            "Content-Type": "application/octet-stream",
            "x-upsert": "true",
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, content=data, headers=headers)
            resp.raise_for_status()
        # Keep a local cache copy too so preview & parsing stay fast
        settings.ensure_dirs()
        local_path = settings.upload_dir / f"{resume_id}_{safe_name}"
        local_path.write_bytes(data)
        return str(local_path), sha256

    settings.ensure_dirs()
    local_path = settings.upload_dir / f"{resume_id}_{safe_name}"
    local_path.write_bytes(data)
    return str(local_path), sha256

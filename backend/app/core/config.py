from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = BACKEND_DIR / "data"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    parsed: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        # Later non-empty entries win inside .env so empty template lines never shadow real values
        if val or key not in parsed:
            parsed[key] = val
    for key, val in parsed.items():
        # Respect real host environment variables (Render/Railway/etc.) first
        if key not in os.environ:
            os.environ[key] = val


_load_dotenv(BACKEND_DIR / ".env")


def _normalize_database_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "ApplyPilot AI")
    env: str = os.getenv("ENV", "development")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))

    database_url: str = _normalize_database_url(
        os.getenv(
            "DATABASE_URL",
            f"sqlite:///{(DEFAULT_DATA_DIR / 'applypilot.db').as_posix()}",
        )
    )
    storage_mode: str = os.getenv("STORAGE_MODE", "local")
    upload_dir: Path = Path(os.getenv("UPLOAD_DIR", str(DEFAULT_DATA_DIR / "uploads")))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "10"))

    supabase_url: str = os.getenv("SUPABASE_URL", "")
    supabase_service_role_key: str = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        or os.getenv("SUPABASE_SECRET_KEY", "")
    )
    supabase_bucket: str = os.getenv("SUPABASE_BUCKET", "resumes")

    ollama_enabled: bool = _env_bool("OLLAMA_ENABLED", False)
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1:8b")

    api_key: str = os.getenv("API_KEY", "")
    cors_origins: List[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS",
                "http://127.0.0.1:8000,http://localhost:8000",
            ).split(",")
            if o.strip()
        ]
    )

    def ensure_dirs(self) -> None:
        DEFAULT_DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()

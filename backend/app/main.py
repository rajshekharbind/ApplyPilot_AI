from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import applications, forms, profile, resume
from app.core.config import settings
from app.core.database import init_db

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Resume-First Universal Job Form Autofill Engine. "
        "Upload once -> Extract everything -> Verify & reuse profile -> Intelligent autofill."
    ),
    lifespan=lifespan,
)

# Allow dashboard + any Chrome extension origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins + ["*"],
    allow_origin_regex=r"^(chrome-extension://.*|http://(localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API v1 routers
app.include_router(resume.router, prefix="/api/v1")
app.include_router(profile.router, prefix="/api/v1")
app.include_router(forms.router, prefix="/api/v1")
app.include_router(applications.router, prefix="/api/v1")


@app.get("/api/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": "0.1.0",
        "storage_mode": settings.storage_mode,
        "ollama_enabled": settings.ollama_enabled,
    }


# Static dashboard & assets
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_dashboard():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/demo-form", include_in_schema=False)
def serve_demo_form():
    return FileResponse(STATIC_DIR / "demo-form.html")

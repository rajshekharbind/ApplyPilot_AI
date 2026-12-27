from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


class ResumeRecord(Base):
    __tablename__ = "resumes"

    id = Column(String(36), primary_key=True, default=new_id)
    filename = Column(String(255), nullable=False)
    file_ext = Column(String(16), nullable=False)
    file_size = Column(Integer, nullable=False)
    sha256 = Column(String(64), nullable=False, index=True)
    storage_path = Column(Text, nullable=False)
    version_label = Column(String(64), nullable=False, default="v1")
    is_active = Column(Boolean, nullable=False, default=False)
    raw_text = Column(Text, nullable=True)
    parser_used = Column(String(64), nullable=True)
    extraction_status = Column(String(32), nullable=False, default="uploaded")
    extraction_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ProfileRecord(Base):
    __tablename__ = "profiles"

    id = Column(String(36), primary_key=True, default="default")
    active_resume_id = Column(String(36), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    is_verified = Column(Boolean, nullable=False, default=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    profile_json = Column(Text, nullable=False, default="{}")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class CustomAnswerRecord(Base):
    __tablename__ = "custom_answers"

    id = Column(String(36), primary_key=True, default=new_id)
    question_key = Column(String(255), unique=True, nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    answer_text = Column(Text, nullable=False)
    category = Column(String(64), nullable=False, default="custom")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ApplicationRecord(Base):
    __tablename__ = "applications"

    id = Column(String(36), primary_key=True, default=new_id)
    resume_id = Column(String(36), ForeignKey("resumes.id", ondelete="SET NULL"), nullable=True)
    job_title = Column(String(255), nullable=True)
    company = Column(String(255), nullable=True)
    job_url = Column(Text, nullable=False)
    platform = Column(String(64), nullable=False, default="generic")
    status = Column(String(64), nullable=False, default="draft_autofilled")
    fields_total = Column(Integer, nullable=False, default=0)
    fields_filled = Column(Integer, nullable=False, default=0)
    fields_missing = Column(Integer, nullable=False, default=0)
    answers_json = Column(Text, nullable=False, default="{}")
    notes = Column(Text, nullable=True)
    applied_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


def init_db() -> None:
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

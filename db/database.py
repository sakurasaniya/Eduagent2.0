"""
database.py — SQLAlchemy engine + session factory for SQLite.

Uses SQLite with aiosqlite for async support. The DB file is created
at runtime in the project root as runs.db.
"""

from __future__ import annotations

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DB_PATH = os.getenv("DATABASE_URL", "sqlite:///./runs.db")

engine = create_engine(
    DB_PATH,
    connect_args={"check_same_thread": False},   # needed for SQLite + FastAPI
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Create all tables. Called on app startup."""
    from db.models import RunArtifactORM   # noqa: F401 — registers the model
    Base.metadata.create_all(bind=engine)

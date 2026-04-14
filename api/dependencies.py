"""
dependencies.py — FastAPI dependency injection.

Provides a DB session per request using the standard
SQLAlchemy generator pattern.
"""

from __future__ import annotations

from typing import Generator

from sqlalchemy.orm import Session

from db.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and close it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

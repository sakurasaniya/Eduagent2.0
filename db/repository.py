"""
repository.py — Data access layer for RunArtifacts.

All DB operations go through this module. The rest of the application
never imports SQLAlchemy directly.
"""

from __future__ import annotations

import json
from typing import List, Optional

from sqlalchemy.orm import Session

from config.logger import get_logger
from db.models import RunArtifactORM
from models.schemas import RunArtifact

logger = get_logger(__name__)


def save_artifact(db: Session, artifact: RunArtifact, user_id: Optional[str] = None) -> RunArtifactORM:
    """Persist a RunArtifact to the database."""
    record = RunArtifactORM(
        run_id=artifact.run_id,
        user_id=user_id,
        grade=artifact.input.grade,
        topic=artifact.input.topic,
        status=artifact.final.status,
        artifact_json=artifact.model_dump_json(by_alias=True),  # ← FIX 4
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    logger.info("Artifact saved | run_id=%s status=%s", artifact.run_id, artifact.final.status)
    return record


def get_artifact(db: Session, run_id: str) -> Optional[RunArtifact]:
    """Fetch a single RunArtifact by run_id."""
    record = db.query(RunArtifactORM).filter(RunArtifactORM.run_id == run_id).first()
    if not record:
        return None
    return RunArtifact.model_validate_json(record.artifact_json)


def get_history(db: Session, user_id: Optional[str] = None, limit: int = 50) -> List[RunArtifact]:
    """
    Return recent RunArtifacts.

    If user_id is provided, filter to that user's runs only.
    """
    query = db.query(RunArtifactORM)
    if user_id:
        query = query.filter(RunArtifactORM.user_id == user_id)
    records = query.order_by(RunArtifactORM.created_at.desc()).limit(limit).all()
    return [RunArtifact.model_validate_json(r.artifact_json) for r in records]
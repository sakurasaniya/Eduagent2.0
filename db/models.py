"""
models.py — SQLAlchemy ORM model for persisting RunArtifacts.

Stores the full RunArtifact as JSON in a single text column.
This is intentional: the audit trail schema evolves frequently and
a JSON blob avoids costly migrations during development.

Production note: If query-ability of sub-fields is needed, extract
run_id, status, grade, topic as indexed columns (already done here)
while keeping the blob for full fidelity retrieval.
"""

from __future__ import annotations

from sqlalchemy import Column, String, Text, DateTime, Integer
from sqlalchemy.sql import func

from db.database import Base


class RunArtifactORM(Base):
    __tablename__ = "run_artifacts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(36), unique=True, nullable=False, index=True)
    user_id = Column(String(100), nullable=True, index=True)   # for GET /history
    grade = Column(Integer, nullable=False)
    topic = Column(String(200), nullable=False)
    status = Column(String(20), nullable=False)                # approved | rejected
    artifact_json = Column(Text, nullable=False)               # full RunArtifact JSON
    created_at = Column(DateTime(timezone=True), server_default=func.now())

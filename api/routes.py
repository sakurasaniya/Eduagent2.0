from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from api.dependencies import get_db
from config.logger import get_logger
from db.repository import save_artifact, get_artifact, get_history

from models.schemas import GeneratorInput, RunArtifact, FinalRecord
from pipeline.agent_pipeline import AgentPipeline

from agents.generator_agent import GeneratorAgent
from agents.reviewer_agent import ReviewerAgent
from agents.refiner_agent import RefinerAgent
from agents.tagger_agent import TaggerAgent

logger = get_logger(__name__)
router = APIRouter()

# ✅ RECOMMENDED: Build pipeline once at startup, not per request
pipeline = AgentPipeline(
    generator=GeneratorAgent(),
    reviewer=ReviewerAgent(),
    refiner=RefinerAgent(),
    tagger=TaggerAgent(),
)


# ---------------- REQUEST ----------------

class GenerateRequest(BaseModel):
    grade: int = Field(..., ge=1, le=12)
    topic: str = Field(..., min_length=2)
    user_id: Optional[str] = None


# ---------------- ROUTES ----------------

@router.post("/generate", response_model=RunArtifact)
def generate(request: GenerateRequest, db: Session = Depends(get_db)):

    logger.info(
        "POST /generate | grade=%d topic='%s'",
        request.grade,
        request.topic,
    )

    input_data = GeneratorInput(
        grade=request.grade,
        topic=request.topic
    )

    try:
        artifact = pipeline.run(input_data)

    except Exception as exc:
        logger.error("Pipeline failed: %s", exc)

        artifact = RunArtifact.start(input_data)
        artifact.final = FinalRecord(
            status="rejected",
            reason=f"Pipeline exception: {str(exc)}"
        )
        artifact.finish()

    save_artifact(db, artifact, user_id=request.user_id)

    return artifact


# ---------------- HISTORY ----------------

@router.get("/history", response_model=List[RunArtifact])
def history(
    user_id: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return get_history(db, user_id=user_id, limit=limit)


# ---------------- FETCH ----------------

@router.get("/artifact/{run_id}", response_model=RunArtifact)
def fetch_artifact(run_id: str, db: Session = Depends(get_db)):

    artifact = get_artifact(db, run_id)

    if not artifact:
        raise HTTPException(status_code=404, detail="Not found")

    return artifact
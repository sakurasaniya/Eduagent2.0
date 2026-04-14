"""
schemas.py — Canonical domain models for Part 2.

Covers:
- Generator output schema
- Reviewer schema (with alias fix for "pass")
- Tagger schema
- Full RunArtifact audit model
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, ConfigDict, model_validator


# ---------------------------------------------------------------------------
# Generator domain
# ---------------------------------------------------------------------------

class ExplanationBlock(BaseModel):
    text: str = Field(..., min_length=20)
    grade: int = Field(..., ge=1, le=12)


class MCQItem(BaseModel):
    question: str = Field(..., min_length=5)
    options: List[str] = Field(..., min_length=4, max_length=4)
    correct_index: int = Field(..., ge=0, le=3)

    @model_validator(mode="after")
    def validate_index(self) -> "MCQItem":
        if not (0 <= self.correct_index < len(self.options)):
            raise ValueError("correct_index out of range")
        return self

    @property
    def correct_answer(self) -> str:
        return self.options[self.correct_index]


class TeacherNotes(BaseModel):
    learning_objective: str = Field(..., min_length=10)
    common_misconceptions: List[str] = Field(..., min_length=1)


class GeneratorInput(BaseModel):
    grade: int = Field(..., ge=1, le=12)
    topic: str = Field(..., min_length=2, max_length=200)


class GeneratorOutput(BaseModel):
    explanation: ExplanationBlock
    mcqs: List[MCQItem] = Field(..., min_length=3, max_length=5)
    teacher_notes: TeacherNotes


# ---------------------------------------------------------------------------
# Reviewer domain
# ---------------------------------------------------------------------------

class ReviewScores(BaseModel):
    age_appropriateness: int = Field(..., ge=1, le=5)
    correctness: int = Field(..., ge=1, le=5)
    clarity: int = Field(..., ge=1, le=5)
    coverage: int = Field(..., ge=1, le=5)

    @property
    def average(self) -> float:
        return (
            self.age_appropriateness
            + self.correctness
            + self.clarity
            + self.coverage
        ) / 4


class FieldFeedback(BaseModel):
    field: str
    issue: str = Field(..., min_length=5)


class ReviewerOutput(BaseModel):
    """
    IMPORTANT:
    'pass' is a reserved keyword → use alias.
    """
    model_config = ConfigDict(populate_by_name=True)

    scores: ReviewScores
    passed: bool = Field(..., alias="pass")
    feedback: List[FieldFeedback] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Tagger domain
# ---------------------------------------------------------------------------

class TaggerOutput(BaseModel):
    subject: str
    topic: str
    grade: int = Field(..., ge=1, le=12)
    difficulty: Literal["Easy", "Medium", "Hard"]
    content_type: List[str] = Field(..., min_length=1)
    blooms_level: Literal[
        "Remembering",
        "Understanding",
        "Applying",
        "Analyzing",
        "Evaluating",
        "Creating",
    ]


# ---------------------------------------------------------------------------
# Run Artifact (FULL AUDIT TRAIL)
# ---------------------------------------------------------------------------

class AttemptRecord(BaseModel):
    attempt: int
    draft: GeneratorOutput
    review: Optional[ReviewerOutput] = None
    refined: Optional[GeneratorOutput] = None
    review_error: Optional[str] = None


class FinalRecord(BaseModel):
    status: Literal["approved", "rejected"]
    content: Optional[GeneratorOutput] = None
    tags: Optional[TaggerOutput] = None
    reason: Optional[str] = None


class RunArtifact(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    input: GeneratorInput
    attempts: List[AttemptRecord] = Field(default_factory=list)
    final: FinalRecord
    timestamps: Dict[str, str] = Field(default_factory=dict)

    # ---------------- Lifecycle helpers ----------------

    @classmethod
    def start(cls, input_data: GeneratorInput) -> "RunArtifact":
        return cls(
            input=input_data,
            final=FinalRecord(status="rejected"),
            timestamps={
                "started_at": datetime.utcnow().isoformat()
            },
        )

    def finish(self) -> None:
        self.timestamps["finished_at"] = datetime.utcnow().isoformat()
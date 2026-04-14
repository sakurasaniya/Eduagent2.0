"""
conftest.py — Shared pytest fixtures and mock factories.

All LLM calls are mocked here so tests run without a real API key.
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock, patch

from models.schemas import (
    ExplanationBlock,
    MCQItem,
    TeacherNotes,
    GeneratorInput,
    GeneratorOutput,
    ReviewScores,
    FieldFeedback,
    ReviewerOutput,
    TaggerOutput,
)


# ---------------------------------------------------------------------------
# Shared input fixture
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_input() -> GeneratorInput:
    return GeneratorInput(grade=5, topic="Fractions as parts of a whole")


# ---------------------------------------------------------------------------
# Content factories
# ---------------------------------------------------------------------------

def make_generator_output() -> GeneratorOutput:
    return GeneratorOutput(
        explanation=ExplanationBlock(
            text="A fraction represents a part of a whole. The bottom number, called the denominator, shows how many equal parts the whole is divided into. The top number, called the numerator, shows how many parts we are talking about.",
            grade=5,
        ),
        mcqs=[
            MCQItem(
                question="What does the denominator in a fraction represent?",
                options=[
                    "The number of parts selected",
                    "The total number of equal parts",
                    "The size of the whole",
                    "The number of fractions",
                ],
                correct_index=1,
            ),
            MCQItem(
                question="Which fraction represents one half?",
                options=["1/4", "2/3", "1/2", "3/4"],
                correct_index=2,
            ),
            MCQItem(
                question="In the fraction 3/5, what is the numerator?",
                options=["5", "3", "8", "2"],
                correct_index=1,
            ),
        ],
        teacher_notes=TeacherNotes(
            learning_objective="Identify the numerator and denominator in a fraction and explain what each represents.",
            common_misconceptions=[
                "Students often confuse numerator and denominator.",
                "Students may think larger denominators always mean larger fractions.",
            ],
        ),
    )


def make_pass_review() -> ReviewerOutput:
    return ReviewerOutput.model_validate({           # ← FIX 6
        "scores": {
            "age_appropriateness": 4,
            "correctness": 4,
            "clarity": 4,
            "coverage": 4,
        },
        "pass": True,
        "feedback": [
            {"field": "explanation.text", "issue": "Clear and grade-appropriate explanation."},
            {"field": "mcqs", "issue": "All MCQs test distinct concepts with plausible distractors."},
        ],
    }, by_alias=True)


def make_fail_review() -> ReviewerOutput:
    return ReviewerOutput.model_validate({           # ← FIX 6
        "scores": {
            "age_appropriateness": 2,
            "correctness": 2,
            "clarity": 2,
            "coverage": 2,
        },
        "pass": False,
        "feedback": [
            {"field": "explanation.text", "issue": "Vocabulary too advanced for Grade 5."},
            {"field": "mcqs[0].question", "issue": "Question is ambiguous and has two plausible correct answers."},
        ],
    }, by_alias=True)


def make_tagger_output() -> TaggerOutput:
    return TaggerOutput(
        subject="Mathematics",
        topic="Fractions",
        grade=5,
        difficulty="Medium",
        content_type=["Explanation", "Quiz"],
        blooms_level="Understanding",
    )
"""
validators.py — Semantic validation on raw dicts before Pydantic parsing.

v2 validators align with the Part 2 strict schema:
  - explanation is a nested dict with 'text' and 'grade'
  - MCQs use correct_index (int) instead of answer (str)
  - teacher_notes required
"""

from __future__ import annotations

from typing import Any, Dict, List

from config.config import settings
from config.logger import get_logger

logger = get_logger(__name__)

ValidationErrors = List[str]


def validate_generator_output_v2(data: Dict[str, Any]) -> ValidationErrors:
    """
    Semantic checks on raw generator output dict (Part 2 schema).

    Returns a list of error strings (empty = valid).
    """
    errors: ValidationErrors = []

    # --- explanation block ---
    explanation = data.get("explanation")
    if not isinstance(explanation, dict):
        errors.append("'explanation' must be a JSON object with 'text' and 'grade'.")
    else:
        if len(explanation.get("text", "")) < 50:
            errors.append("explanation.text is too short (< 50 chars).")
        if not isinstance(explanation.get("grade"), int):
            errors.append("explanation.grade must be an integer.")

    # --- MCQ count ---
    mcqs = data.get("mcqs", [])
    min_q = settings.generator.min_mcqs
    max_q = settings.generator.max_mcqs
    if not (min_q <= len(mcqs) <= max_q):
        errors.append(f"MCQ count {len(mcqs)} outside range [{min_q}, {max_q}].")

    for i, mcq in enumerate(mcqs):
        errors.extend(_validate_mcq_v2(i, mcq))

    # --- teacher_notes ---
    notes = data.get("teacher_notes")
    if not isinstance(notes, dict):
        errors.append("'teacher_notes' must be a JSON object.")
    else:
        if len(notes.get("learning_objective", "")) < 10:
            errors.append("teacher_notes.learning_objective is too short.")
        if not isinstance(notes.get("common_misconceptions"), list) or \
                len(notes.get("common_misconceptions", [])) < 1:
            errors.append("teacher_notes.common_misconceptions must be a non-empty list.")

    if errors:
        logger.warning("Generator output validation failed: %s", errors)

    return errors


def _validate_mcq_v2(index: int, mcq: Dict[str, Any]) -> ValidationErrors:
    errors: ValidationErrors = []
    prefix = f"mcqs[{index}]"

    options = mcq.get("options", [])
    correct_index = mcq.get("correct_index")
    question = mcq.get("question", "")

    if len(options) != 4:
        errors.append(f"{prefix}: expected 4 options, got {len(options)}.")

    if not question:
        errors.append(f"{prefix}: question text is empty.")

    if correct_index is None:
        errors.append(f"{prefix}: correct_index is missing.")
    elif not isinstance(correct_index, int):
        errors.append(f"{prefix}: correct_index must be an integer.")
    elif not (0 <= correct_index < len(options)):
        errors.append(f"{prefix}: correct_index {correct_index} out of range.")

    if len(set(options)) != len(options):
        errors.append(f"{prefix}: options contain duplicates.")

    return errors

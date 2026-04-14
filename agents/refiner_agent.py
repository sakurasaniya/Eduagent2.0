"""
refiner_agent.py — Improves content using structured reviewer feedback.

Rules per spec:
- Maximum 2 refinement attempts (enforced by the pipeline, not here).
- Each attempt is logged with attempt number.
- Uses a separate prompt focused on targeted editing.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from pydantic import ValidationError

from config.config import settings
from config.logger import get_logger
from models.schemas import GeneratorInput, GeneratorOutput, ReviewerOutput
from services.deepseek_client import DeepSeekClient, DeepSeekClientError
from utils.json_parser import extract_json, JSONParseError

logger = get_logger(__name__)
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "refiner_prompt.txt"


class RefinerAgentError(Exception):
    pass


class RefinerAgent:
    """Refines content based on reviewer field-level feedback."""

    def __init__(self, client: Optional[DeepSeekClient] = None) -> None:
        self._client = client or DeepSeekClient()
        self._system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")
        logger.info("RefinerAgent ready.")

    def refine(
        self,
        generator_input: GeneratorInput,
        current_content: GeneratorOutput,
        review: ReviewerOutput,
        attempt_number: int,
    ) -> GeneratorOutput:
        """
        Produce an improved version of current_content.

        Args:
            generator_input: Original grade + topic.
            current_content: The content that failed review.
            review:          The reviewer's scored feedback.
            attempt_number:  1 or 2 — logged for audit trail.
        """
        logger.info(
            "Refinement attempt %d started | avg_score=%.2f feedback_count=%d",
            attempt_number,
            review.scores.average,
            len(review.feedback),
        )

        user_message = self._build_user_message(generator_input, current_content, review)

        try:
            raw = self._client.complete(
                system_prompt=self._system_prompt,
                user_message=user_message,
                temperature=settings.refiner.temperature,
                max_tokens=settings.refiner.max_tokens,
                json_mode=True,
            )
        except DeepSeekClientError as exc:
            raise RefinerAgentError(f"API call failed: {exc}") from exc

        return self._parse(raw, generator_input.grade)

    # ------------------------------------------------------------------

    @staticmethod
    def _build_user_message(
        generator_input: GeneratorInput,
        content: GeneratorOutput,
        review: ReviewerOutput,
    ) -> str:
        feedback_lines = [
            f"  - [{fb.field}] {fb.issue}" for fb in review.feedback
        ]
        scores = review.scores
        return (
            f"Grade: {generator_input.grade}\n"
            f"Topic: {generator_input.topic}\n\n"
            f"Current scores — "
            f"age_appropriateness: {scores.age_appropriateness}, "
            f"correctness: {scores.correctness}, "
            f"clarity: {scores.clarity}, "
            f"coverage: {scores.coverage}\n\n"
            f"Issues to fix:\n" + "\n".join(feedback_lines) + "\n\n"
            f"Current content:\n{json.dumps(content.model_dump(), indent=2)}"
        )

    @staticmethod
    def _parse(raw: str, grade: int) -> GeneratorOutput:
        try:
            data = extract_json(raw)
        except JSONParseError as exc:
            raise RefinerAgentError(f"JSON extraction failed: {exc}") from exc

        if isinstance(data.get("explanation"), dict):
            data["explanation"].setdefault("grade", grade)

        try:
            return GeneratorOutput(**data)
        except ValidationError as exc:
            raise RefinerAgentError(f"Schema validation failed: {exc}") from exc

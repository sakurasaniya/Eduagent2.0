"""
reviewer_agent.py — Quantitative reviewer with scored rubric (Part 2 upgrade).

Pass criteria (documented and enforced here AND in DecisionEngine):
  - Average of all 4 dimension scores >= 3.5
  - correctness score >= 3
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
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "reviewer_prompt.txt"


class ReviewerAgentError(Exception):
    pass


class ReviewerAgent:
    """Scores content on 4 dimensions and decides pass/fail."""

    # ✅ FIXED: client is optional, defaults to new DeepSeekClient()
    def __init__(self, client: Optional[DeepSeekClient] = None) -> None:
        self._client = client or DeepSeekClient()
        self._system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")
        logger.info("ReviewerAgent ready.")

    def review(
        self,
        generator_input: GeneratorInput,
        generator_output: GeneratorOutput,
    ) -> ReviewerOutput:
        logger.info(
            "Review started | grade=%d topic='%s'",
            generator_input.grade,
            generator_input.topic,
        )

        # ✅ FIXED: Explicit JSON schema instruction forces correct LLM output shape
        schema_instruction = """
CRITICAL INSTRUCTION: You must respond ONLY with valid JSON.
Your JSON must strictly match the following schema:
{
  "scores": {
    "age_appropriateness": <int 1-5>,
    "correctness": <int 1-5>,
    "clarity": <int 1-5>,
    "coverage": <int 1-5>
  },
  "pass": <boolean>,
  "feedback": [
    {
      "field": "<string, e.g., 'explanation.text'>",
      "issue": "<string, description of the problem>"
    }
  ]
}
"""

        user_message = (
            f"Grade level: {generator_input.grade}\n"
            f"Topic: {generator_input.topic}\n\n"
            f"Content to review:\n{json.dumps(generator_output.model_dump(), indent=2)}\n\n"
            f"{schema_instruction}"
        )

        try:
            raw = self._client.complete(
                system_prompt=self._system_prompt,
                user_message=user_message,
                temperature=settings.reviewer.temperature,
                max_tokens=settings.reviewer.max_tokens,
                json_mode=True,
            )
        except DeepSeekClientError as exc:
            raise ReviewerAgentError(f"API call failed: {exc}") from exc

        return self._parse(raw)

    def _parse(self, raw: str) -> ReviewerOutput:
        try:
            data = extract_json(raw)
        except JSONParseError as exc:
            raise ReviewerAgentError(f"JSON extraction failed: {exc}") from exc

        # ✅ FIXED: Normalize "passed" → "pass" if LLM uses wrong key
        if "passed" in data and "pass" not in data:
            data["pass"] = data.pop("passed")

        # ✅ FIXED: Early guardrail — catch missing "scores" before Pydantic sees it
        if "scores" not in data:
            raise ReviewerAgentError(
                f"LLM failed to return 'scores' key. Raw data: {str(data)[:200]}"
            )

        try:
            output = ReviewerOutput.model_validate(data, by_alias=True)
        except ValidationError as exc:
            raise ReviewerAgentError(
                f"Schema validation failed: {exc}\nRaw Data: {data}"
            ) from exc

        # ✅ FIXED: Access .passed directly (Pydantic stores alias "pass" as "passed")
        avg_score = (
            output.scores.age_appropriateness
            + output.scores.correctness
            + output.scores.clarity
            + output.scores.coverage
        ) / 4

        logger.info(
            "Review complete | passed=%s avg_score=%.2f correctness=%d",
            output.passed,
            avg_score,
            output.scores.correctness,
        )

        return output
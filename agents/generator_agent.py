"""
generator_agent.py — Produces grade-appropriate educational content (Part 2 strict schema).

Improvements:
- Stronger error handling
- Clean retry logic with explicit attempt tracking
- Robust JSON parsing fallback
- Grade patch safety
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional, List

from pydantic import ValidationError

from config.config import settings
from config.logger import get_logger
from models.schemas import GeneratorInput, GeneratorOutput
from services.deepseek_client import DeepSeekClient, DeepSeekClientError
from utils.json_parser import extract_json, JSONParseError
from utils.validators import validate_generator_output_v2

logger = get_logger(__name__)
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "generator_prompt.txt"


class GeneratorAgentError(Exception):
    pass


class GeneratorAgent:
    """Generates educational content with strict schema validation."""

    def __init__(self, client: Optional[DeepSeekClient] = None) -> None:
        self._client = client or DeepSeekClient()
        self._system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")
        logger.info("GeneratorAgent ready.")

    def generate(
        self,
        input_data: GeneratorInput,
        feedback: Optional[List[str]] = None,
    ) -> GeneratorOutput:
        """
        Generate content with max 2 attempts.

        - Attempt 1: normal generation
        - Attempt 2: retry after failure
        """

        logger.info(
            "Generation started | grade=%d topic='%s' refinement=%s",
            input_data.grade,
            input_data.topic,
            bool(feedback),
        )

        last_error = None

        for attempt in range(1, 3):  # max 2 attempts
            try:
                raw = self._client.complete(
                    system_prompt=self._system_prompt,
                    user_message=self._build_user_message(input_data, feedback),
                    temperature=settings.generator.temperature,
                    max_tokens=settings.generator.max_tokens,
                    json_mode=True,
                )

                result = self._parse(raw, input_data.grade)

                logger.info(
                    "Generation success | attempt=%d mcqs=%d",
                    attempt,
                    len(result.mcqs),
                )

                return result

            except (GeneratorAgentError, ValidationError, DeepSeekClientError) as exc:
                last_error = str(exc)

                logger.warning(
                    "Generation failed | attempt=%d error=%s",
                    attempt,
                    last_error,
                )

                if attempt == 2:
                    break

        # Final failure (graceful)
        raise GeneratorAgentError(f"Generator failed after retries: {last_error}")

    # ------------------------------------------------------------------

    @staticmethod
    def _build_user_message(
        input_data: GeneratorInput,
        feedback: Optional[List[str]],
    ) -> str:
        parts = [
            f"Grade: {input_data.grade}",
            f"Topic: {input_data.topic}",
        ]

        if feedback:
            formatted = "\n".join(f"- {f}" for f in feedback)
            parts.append(f"\nReviewer feedback to address:\n{formatted}")

        return "\n".join(parts)

    # ------------------------------------------------------------------

    @staticmethod
    def _parse(raw: str, grade: int) -> GeneratorOutput:
        """
        Parse + validate LLM output safely.
        """

        # Step 1: Extract JSON
        try:
            data = extract_json(raw)
        except JSONParseError:
            # fallback extraction
            try:
                match = re.search(r"\{.*\}", raw, re.DOTALL)
                if match:
                    data = json.loads(match.group())
                else:
                    raise
            except Exception as exc:
                raise GeneratorAgentError(f"JSON extraction failed: {exc}") from exc

        # Step 2: Patch missing grade
        if isinstance(data.get("explanation"), dict):
            data["explanation"].setdefault("grade", grade)

        # Step 3: Semantic validation
        errors = validate_generator_output_v2(data)
        if errors:
            raise GeneratorAgentError(
                f"Semantic validation failed: {'; '.join(errors)}"
            )

        # Step 4: Schema validation
        try:
            return GeneratorOutput(**data)
        except ValidationError as exc:
            raise GeneratorAgentError(f"Schema validation failed: {exc}") from exc
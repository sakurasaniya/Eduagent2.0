"""
tagger_agent.py — Classifies approved content with educational taxonomy tags.

Only runs on APPROVED content (after final pass decision).
Uses very low temperature for deterministic classification.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from pydantic import ValidationError

from config.config import settings
from config.logger import get_logger
from models.schemas import GeneratorInput, GeneratorOutput, TaggerOutput
from services.deepseek_client import DeepSeekClient, DeepSeekClientError
from utils.json_parser import extract_json, JSONParseError

logger = get_logger(__name__)
_PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "tagger_prompt.txt"


class TaggerAgentError(Exception):
    pass


class TaggerAgent:
    """Assigns subject, difficulty, Bloom's level, and content type tags."""

    # ✅ FIXED: client is optional, defaults to new DeepSeekClient()
    def __init__(self, client: Optional[DeepSeekClient] = None) -> None:
        self._client = client or DeepSeekClient()
        self._system_prompt = _PROMPT_PATH.read_text(encoding="utf-8")
        logger.info("TaggerAgent ready.")

    def tag(
        self,
        generator_input: GeneratorInput,
        content: GeneratorOutput,
    ) -> TaggerOutput:
        """
        Classify approved content.

        Args:
            generator_input: Grade + topic for context.
            content:         The approved GeneratorOutput.

        Returns:
            TaggerOutput with full taxonomy classification.
        """
        logger.info(
            "Tagging started | grade=%d topic='%s'",
            generator_input.grade,
            generator_input.topic,
        )

        user_message = (
            f"Grade: {generator_input.grade}\n"
            f"Topic: {generator_input.topic}\n\n"
            f"Content:\n{json.dumps(content.model_dump(), indent=2)}"
        )

        try:
            raw = self._client.complete(
                system_prompt=self._system_prompt,
                user_message=user_message,
                temperature=settings.tagger.temperature,
                max_tokens=settings.tagger.max_tokens,
                json_mode=True,
            )
        except DeepSeekClientError as exc:
            raise TaggerAgentError(f"API call failed: {exc}") from exc

        return self._parse(raw)

    def _parse(self, raw: str) -> TaggerOutput:
        try:
            data = extract_json(raw)
        except JSONParseError as exc:
            raise TaggerAgentError(f"JSON extraction failed: {exc}") from exc

        try:
            output = TaggerOutput(**data)
        except ValidationError as exc:
            raise TaggerAgentError(f"Schema validation failed: {exc}") from exc

        logger.info(
            "Tagging complete | subject='%s' difficulty=%s blooms=%s",
            output.subject,
            output.difficulty,
            output.blooms_level,
        )
        return output
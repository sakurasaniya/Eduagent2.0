"""
json_parser.py — Robust JSON extraction from LLM output.

LLMs occasionally wrap JSON in markdown code fences or add a preamble.
This module strips all of that and returns clean, parseable JSON.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict

from config.logger import get_logger

logger = get_logger(__name__)


class JSONParseError(Exception):
    """Raised when we cannot extract valid JSON from the model output."""


def extract_json(raw: str) -> Dict[str, Any]:
    """
    Best-effort JSON extraction from a string that may include markdown fences.

    Strategy:
    1. Strip triple-backtick fences (```json ... ``` or ``` ... ```).
    2. Attempt direct parse.
    3. Try to locate the first { ... } block.
    4. Raise JSONParseError if all attempts fail.
    """
    text = raw.strip()

    # Step 1 — strip code fences
    fenced = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    fenced = re.sub(r"\s*```$", "", fenced).strip()

    # Step 2 — direct parse
    try:
        return json.loads(fenced)
    except json.JSONDecodeError:
        logger.debug("Direct JSON parse failed; attempting brace extraction.")

    # Step 3 — extract first complete {...} block
    match = re.search(r"\{.*\}", fenced, flags=re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    raise JSONParseError(
        f"Could not extract valid JSON from model output. "
        f"Raw (first 300 chars): {raw[:300]}"
    )


def safe_dumps(obj: Any, indent: int = 2) -> str:
    """Serialize to JSON, falling back to str() on unencodable types."""
    try:
        return json.dumps(obj, indent=indent)
    except (TypeError, ValueError) as exc:
        logger.warning("JSON serialization failed: %s", exc)
        return str(obj)

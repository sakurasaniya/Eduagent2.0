"""
responses.py — Wrapper models for raw API responses.

Keeping API response shapes separate from domain schemas lets us
swap API providers without touching business logic.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class DeepSeekMessage(BaseModel):
    role: str
    content: str


class DeepSeekChoice(BaseModel):
    index: int
    message: DeepSeekMessage
    finish_reason: Optional[str] = None


class DeepSeekUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class DeepSeekResponse(BaseModel):
    """Typed wrapper around a raw DeepSeek /v1/chat/completions response."""

    id: str
    model: str
    choices: List[DeepSeekChoice]
    usage: Optional[DeepSeekUsage] = None

    @property
    def content(self) -> str:
        """Shortcut to the first choice's message content."""
        return self.choices[0].message.content

    @property
    def tokens_used(self) -> int:
        return self.usage.total_tokens if self.usage else 0

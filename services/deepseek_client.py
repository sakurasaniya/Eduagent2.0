"""
deepseek_client.py — DeepSeek API client using the OpenAI-compatible SDK.

DeepSeek's API is fully OpenAI-compatible. The official docs recommend
using the OpenAI Python SDK with base_url="https://api.deepseek.com".

This approach is preferred over raw httpx because:
- It's the officially recommended method in DeepSeek's docs
- Handles retries, streaming, and response parsing correctly
- response_format={"type": "json_object"} is natively supported
- Easier to swap to OpenAI or another provider if needed

Correct endpoint: https://api.deepseek.com/chat/completions
Model name: deepseek-chat
"""

from __future__ import annotations

import time
from typing import Optional

from openai import OpenAI, APIError, APITimeoutError, APIConnectionError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config.config import settings
from config.logger import get_logger

logger = get_logger(__name__)


class DeepSeekClientError(Exception):
    """Raised for any unrecoverable error from the DeepSeek client."""


class DeepSeekClient:
    """
    Typed wrapper around the DeepSeek chat completions API.

    Uses the OpenAI SDK with DeepSeek's base URL — the officially
    recommended integration pattern per DeepSeek docs.
    """

    def __init__(self) -> None:
        cfg = settings.deepseek
        cfg.validate()

        self._client = OpenAI(
            api_key=cfg.api_key,
            base_url=cfg.base_url,   # https://api.deepseek.com
            timeout=cfg.timeout,
            max_retries=0,           # We handle retries ourselves via tenacity
        )
        self._model = cfg.model      # deepseek-chat
        self._max_retries = cfg.max_retries

        logger.info(
            "DeepSeekClient initialised | model=%s base_url=%s",
            self._model,
            cfg.base_url,
        )

    def complete(
        self,
        *,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        json_mode: bool = True,
    ) -> str:
        """
        Send a chat completion request and return the content string.

        Args:
            system_prompt: The system-role message.
            user_message:  The user-role message.
            temperature:   Sampling temperature (0.0 – 2.0).
            max_tokens:    Maximum tokens in the response.
            json_mode:     Enforce JSON output via response_format.
                           IMPORTANT: prompts must also instruct the model
                           to produce JSON (DeepSeek requirement).

        Returns:
            The model's text response.

        Raises:
            DeepSeekClientError: On non-retryable errors or exhausted retries.
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        response_format = {"type": "json_object"} if json_mode else None

        return self._call_with_retry(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=response_format,
        )

    def _call_with_retry(
        self,
        messages: list,
        temperature: float,
        max_tokens: int,
        response_format: Optional[dict],
    ) -> str:

        @retry(
            retry=retry_if_exception_type((APIConnectionError, APITimeoutError)),
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=2, max=30),
            reraise=True,
        )
        def _inner() -> str:
            return self._call(messages, temperature, max_tokens, response_format)

        try:
            return _inner()
        except (APIConnectionError, APITimeoutError) as exc:
            raise DeepSeekClientError(
                f"Network error after {self._max_retries} retries: {exc}"
            ) from exc
        except APIError as exc:
            raise DeepSeekClientError(
                f"DeepSeek API error {exc.status_code}: {exc.message}"
            ) from exc
        except Exception as exc:
            raise DeepSeekClientError(f"Unexpected error: {exc}") from exc

    def _call(
        self,
        messages: list,
        temperature: float,
        max_tokens: int,
        response_format: Optional[dict],
    ) -> str:
        t0 = time.monotonic()

        logger.debug(
            "API request | model=%s temperature=%s max_tokens=%s json_mode=%s",
            self._model, temperature, max_tokens, response_format is not None,
        )

        kwargs = dict(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if response_format:
            kwargs["response_format"] = response_format

        response = self._client.chat.completions.create(**kwargs)

        elapsed = time.monotonic() - t0
        tokens = response.usage.total_tokens if response.usage else 0
        content = response.choices[0].message.content or ""

        logger.info(
            "API response | tokens=%d elapsed=%.2fs finish_reason=%s",
            tokens,
            elapsed,
            response.choices[0].finish_reason,
        )

        return content
"""
config.py — Central configuration via environment variables.

All runtime settings are loaded here. Downstream modules import from this
module rather than calling os.getenv directly, which gives us a single
source of truth and a clear failure point on misconfiguration.
"""

import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class DeepSeekConfig:
    """Connection and model settings for the DeepSeek API."""

    api_key: str = field(default_factory=lambda: os.getenv("DEEPSEEK_API_KEY", ""))
    base_url: str = field(
        default_factory=lambda: os.getenv(
            "DEEPSEEK_BASE_URL", "https://api.deepseek.com"
        )
    )
    model: str = field(
        default_factory=lambda: os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    )
    max_retries: int = field(
        default_factory=lambda: int(os.getenv("MAX_RETRIES", "3"))
    )
    timeout: float = field(
        default_factory=lambda: float(os.getenv("REQUEST_TIMEOUT", "60"))
    )

    def validate(self) -> None:
        """Raise immediately if the key is missing — fail fast, fail loud."""
        if not self.api_key:
            raise EnvironmentError(
                "DEEPSEEK_API_KEY is not set. "
                "Copy .env.example → .env and add your key."
            )


@dataclass(frozen=True)
class GeneratorConfig:
    """Hyper-parameters for the Generator agent."""

    temperature: float = 0.7          # Some creativity, not chaos
    max_tokens: int = 2048
    min_mcqs: int = 3
    max_mcqs: int = 5


@dataclass(frozen=True)
class ReviewerConfig:
    """Hyper-parameters for the Reviewer agent."""

    temperature: float = 0.2
    max_tokens: int = 1024
    # Pass rule: average score across 4 dimensions >= pass_threshold
    # AND correctness dimension >= min_correctness
    pass_threshold: float = 3.5
    min_correctness: int = 3


@dataclass(frozen=True)
class RefinerConfig:
    """Hyper-parameters for the Refiner agent."""

    temperature: float = 0.6
    max_tokens: int = 2048
    max_attempts: int = 2             # Hard cap per spec


@dataclass(frozen=True)
class TaggerConfig:
    """Hyper-parameters for the Tagger agent."""

    temperature: float = 0.1          # Very deterministic classification
    max_tokens: int = 512


@dataclass(frozen=True)
class AppConfig:
    """Top-level application config aggregating all sub-configs."""

    deepseek: DeepSeekConfig = field(default_factory=DeepSeekConfig)
    generator: GeneratorConfig = field(default_factory=GeneratorConfig)
    reviewer: ReviewerConfig = field(default_factory=ReviewerConfig)
    refiner: RefinerConfig = field(default_factory=RefinerConfig)
    tagger: TaggerConfig = field(default_factory=TaggerConfig)
    log_level: str = field(
        default_factory=lambda: os.getenv("LOG_LEVEL", "INFO")
    )


# Module-level singleton — import this everywhere
settings = AppConfig()

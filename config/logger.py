"""
logger.py — Structured logging setup for the entire application.

Uses a consistent format so log lines are easy to grep and parse.
Every module gets its own child logger via `get_logger(__name__)`.
"""

import logging
import sys
from typing import Optional

from config.config import settings

_LOG_FORMAT = (
    "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
)
_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"

_root_configured = False


def _configure_root() -> None:
    """One-time root logger configuration."""
    global _root_configured
    if _root_configured:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))

    root = logging.getLogger()
    root.setLevel(settings.log_level)
    root.addHandler(handler)
    _root_configured = True


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Return a named child logger.

    Usage:
        from config.logger import get_logger
        logger = get_logger(__name__)
    """
    _configure_root()
    return logging.getLogger(name or "ai_assessment")

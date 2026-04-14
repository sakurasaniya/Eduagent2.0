"""
decision_engine.py — Pass/fail decision logic.

Pass criteria (documented here and in reviewer_prompt.txt):
  - Average score across all 4 dimensions >= 3.5
  - correctness dimension score >= 3

These thresholds are read from settings so they can be tuned without
touching this file.
"""

from __future__ import annotations

from config.config import settings
from config.logger import get_logger
from models.schemas import ReviewerOutput

logger = get_logger(__name__)


class DecisionEngine:
    """
    Evaluates reviewer output and makes the pass/fail decision.

    The LLM is asked to return passed=true/false, but we re-verify
    against the rubric thresholds in code. This prevents the LLM from
    drifting on its own pass/fail calibration.
    """

    def evaluate(self, review: ReviewerOutput) -> bool:
        """
        Return True if content passes quality thresholds.

        Overrides the LLM's own passed field with a deterministic
        code-side check to ensure consistency.
        """
        cfg = settings.reviewer
        avg = review.scores.average
        correctness = review.scores.correctness

        passes = avg >= cfg.pass_threshold and correctness >= cfg.min_correctness

        logger.info(
            "Decision | avg_score=%.2f correctness=%d threshold=%.1f min_correctness=%d → passed=%s",
            avg,
            correctness,
            cfg.pass_threshold,
            cfg.min_correctness,
            passes,
        )

        # If LLM and code disagree, trust code and log the discrepancy
        if review.passed != passes:
            logger.warning(
                "LLM pass/fail (%s) overridden by code-side threshold check (%s).",
                review.passed,
                passes,
            )

        return passes

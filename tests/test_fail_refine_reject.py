"""
test_fail_refine_reject.py — Test 3: fail → refine → fail → rejected.

Scenario:
  - Generation fails review.
  - Refinement attempt 1 → still fails.
  - Refinement attempt 2 → still fails.
  - Pipeline exhausts max_attempts (2).
  - RunArtifact status = "rejected".
  - Tagger is NOT called.

All LLM calls are mocked.
"""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock

from agents.generator_agent import GeneratorAgent
from agents.reviewer_agent import ReviewerAgent
from agents.refiner_agent import RefinerAgent
from agents.tagger_agent import TaggerAgent
from models.schemas import GeneratorInput
from pipeline.agent_pipeline import AgentPipeline
from pipeline.decision_engine import DecisionEngine
from tests.conftest import (
    make_generator_output,
    make_fail_review,
    make_tagger_output,
)


class TestFailRefineRejectOrchestration:

    def test_always_fail_results_in_rejected(self, sample_input: GeneratorInput):
        """
        Pipeline should:
        1. Generate.
        2. Review → FAIL.
        3. Refine attempt 1 → Review → FAIL.
        4. Refine attempt 2 → Review → FAIL.
        5. Max attempts (2) exhausted → status = rejected.
        6. Tagger NOT called.
        """
        content = make_generator_output()
        fail_review = make_fail_review()

        mock_generator = MagicMock(spec=GeneratorAgent)
        mock_generator.generate.return_value = content

        mock_reviewer = MagicMock(spec=ReviewerAgent)
        # Every review call returns fail
        mock_reviewer.review.return_value = fail_review

        mock_refiner = MagicMock(spec=RefinerAgent)
        mock_refiner.refine.return_value = content   # refiner returns content but it still fails review

        mock_tagger = MagicMock(spec=TaggerAgent)

        pipeline = AgentPipeline(
            generator=mock_generator,
            reviewer=mock_reviewer,
            refiner=mock_refiner,
            tagger=mock_tagger,
            decision_engine=DecisionEngine(),
        )

        artifact = pipeline.run(sample_input)

        # ── Assertions ────────────────────────────────────────────────
        assert artifact.final.status == "rejected"
        assert artifact.final.content is None
        assert artifact.final.tags is None

        # Refiner called exactly max_attempts times (2)
        assert mock_refiner.refine.call_count == 2

        # Reviewer called: 1 (initial) + 2 (after each refinement) = 3
        assert mock_reviewer.review.call_count == 3

        # Tagger was never called
        mock_tagger.tag.assert_not_called()

        # Timestamps still present even on rejection
        assert "started_at" in artifact.timestamps
        assert "finished_at" in artifact.timestamps

    def test_attempts_list_length_on_rejection(self, sample_input: GeneratorInput):
        """Attempt records should capture every generation+review cycle."""
        content = make_generator_output()
        fail_review = make_fail_review()

        mock_generator = MagicMock(spec=GeneratorAgent)
        mock_generator.generate.return_value = content

        mock_reviewer = MagicMock(spec=ReviewerAgent)
        mock_reviewer.review.return_value = fail_review

        mock_refiner = MagicMock(spec=RefinerAgent)
        mock_refiner.refine.return_value = content

        mock_tagger = MagicMock(spec=TaggerAgent)

        pipeline = AgentPipeline(
            generator=mock_generator,
            reviewer=mock_reviewer,
            refiner=mock_refiner,
            tagger=mock_tagger,
            decision_engine=DecisionEngine(),
        )

        artifact = pipeline.run(sample_input)

        # Attempt records: initial + 2 refinement rounds = 3 total
        assert len(artifact.attempts) == 3

        # All attempts have review data (full audit trail)
        for attempt_record in artifact.attempts:
            assert attempt_record.review is not None
            assert attempt_record.draft is not None

    def test_bounded_refinements_respected(self, sample_input: GeneratorInput):
        """Refiner must never be called more than max_attempts times."""
        content = make_generator_output()
        fail_review = make_fail_review()

        mock_generator = MagicMock(spec=GeneratorAgent)
        mock_generator.generate.return_value = content

        mock_reviewer = MagicMock(spec=ReviewerAgent)
        mock_reviewer.review.return_value = fail_review

        mock_refiner = MagicMock(spec=RefinerAgent)
        mock_refiner.refine.return_value = content

        mock_tagger = MagicMock(spec=TaggerAgent)

        pipeline = AgentPipeline(
            generator=mock_generator,
            reviewer=mock_reviewer,
            refiner=mock_refiner,
            tagger=mock_tagger,
            decision_engine=DecisionEngine(),
        )

        pipeline.run(sample_input)

        # Hard cap: refiner called at most max_attempts times
        from config.config import settings
        assert mock_refiner.refine.call_count <= settings.refiner.max_attempts

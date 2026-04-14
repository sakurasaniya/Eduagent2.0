"""
test_pass_refine_pass.py — Test 2: fail → refine → pass orchestration.

Scenario:
  - First generation fails review.
  - Refiner produces improved content.
  - Second review passes.
  - Tagger runs on approved content.
  - RunArtifact status = "approved", refinement_count = 1.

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
    make_pass_review,
    make_fail_review,
    make_tagger_output,
)


class TestFailRefinePasOrchestration:

    def test_fail_then_refine_then_pass(self, sample_input: GeneratorInput):
        """
        Pipeline should:
        1. Generate initial draft.
        2. Review → FAIL.
        3. Refine once.
        4. Review refined → PASS.
        5. Tag approved content.
        6. Return artifact with status=approved and 2 attempt records.
        """
        initial_content = make_generator_output()
        refined_content = make_generator_output()  # same structure, "improved"
        fail_review = make_fail_review()
        pass_review = make_pass_review()
        tags = make_tagger_output()

        # Build mocked agents
        mock_generator = MagicMock(spec=GeneratorAgent)
        mock_generator.generate.return_value = initial_content

        mock_reviewer = MagicMock(spec=ReviewerAgent)
        # First call → fail, second call → pass
        mock_reviewer.review.side_effect = [fail_review, pass_review]

        mock_refiner = MagicMock(spec=RefinerAgent)
        mock_refiner.refine.return_value = refined_content

        mock_tagger = MagicMock(spec=TaggerAgent)
        mock_tagger.tag.return_value = tags

        pipeline = AgentPipeline(
            generator=mock_generator,
            reviewer=mock_reviewer,
            refiner=mock_refiner,
            tagger=mock_tagger,
            decision_engine=DecisionEngine(),
        )

        artifact = pipeline.run(sample_input)

        # ── Assertions ────────────────────────────────────────────────
        assert artifact.final.status == "approved"
        assert artifact.final.tags is not None
        assert artifact.final.content is not None

        # Two attempt records: initial (failed) + post-refine (passed)
        assert len(artifact.attempts) == 2
        assert artifact.attempts[0].attempt == 1
        assert artifact.attempts[0].refined is not None   # refinement happened

        # Refiner was called exactly once
        mock_refiner.refine.assert_called_once()

        # Reviewer was called twice
        assert mock_reviewer.review.call_count == 2

        # Tagger was called once (on approved content)
        mock_tagger.tag.assert_called_once()

        # Timestamps present
        assert "started_at" in artifact.timestamps
        assert "finished_at" in artifact.timestamps

    def test_run_id_is_unique(self, sample_input: GeneratorInput):
        """Each pipeline run must produce a unique run_id."""
        content = make_generator_output()
        pass_review = make_pass_review()
        tags = make_tagger_output()

        def make_pipeline():
            mock_generator = MagicMock(spec=GeneratorAgent)
            mock_generator.generate.return_value = content
            mock_reviewer = MagicMock(spec=ReviewerAgent)
            mock_reviewer.review.return_value = pass_review
            mock_refiner = MagicMock(spec=RefinerAgent)
            mock_tagger = MagicMock(spec=TaggerAgent)
            mock_tagger.tag.return_value = tags
            return AgentPipeline(
                generator=mock_generator,
                reviewer=mock_reviewer,
                refiner=mock_refiner,
                tagger=mock_tagger,
                decision_engine=DecisionEngine(),
            )

        artifact1 = make_pipeline().run(sample_input)
        artifact2 = make_pipeline().run(sample_input)

        assert artifact1.run_id != artifact2.run_id

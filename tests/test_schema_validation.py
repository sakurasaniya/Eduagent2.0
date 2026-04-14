"""
test_schema_validation.py — Test 1: Schema validation failure handling.

Verifies that the GeneratorAgent raises GeneratorAgentError (not a raw
Pydantic error) when the LLM returns structurally invalid output.
Also verifies the validator catches semantic errors (bad correct_index,
missing teacher_notes, etc.).
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock, patch

from agents.generator_agent import GeneratorAgent, GeneratorAgentError
from models.schemas import GeneratorInput
from utils.validators import validate_generator_output_v2


# ---------------------------------------------------------------------------
# Agent-level: LLM returns invalid JSON
# ---------------------------------------------------------------------------

class TestGeneratorAgentSchemaFailure:

    def test_raises_on_invalid_json(self):
        """Agent must raise GeneratorAgentError when LLM returns non-JSON."""
        mock_client = MagicMock()
        mock_client.complete.return_value = "This is not JSON at all."

        agent = GeneratorAgent(client=mock_client)

        with pytest.raises(GeneratorAgentError, match="JSON extraction failed"):
            agent.generate(GeneratorInput(grade=5, topic="Fractions"))

    def test_raises_on_missing_teacher_notes(self):
        """Agent must raise GeneratorAgentError when teacher_notes is absent."""
        bad_output = {
            "explanation": {"text": "A fraction is a part of a whole number and shows equal division.", "grade": 5},
            "mcqs": [
                {"question": "What is a fraction?", "options": ["A", "B", "C", "D"], "correct_index": 0},
                {"question": "What is the denominator?", "options": ["A", "B", "C", "D"], "correct_index": 1},
                {"question": "What is the numerator?", "options": ["A", "B", "C", "D"], "correct_index": 2},
            ],
            # teacher_notes intentionally missing
        }

        mock_client = MagicMock()
        mock_client.complete.return_value = json.dumps(bad_output)

        agent = GeneratorAgent(client=mock_client)

        # Should fail on first attempt and retry — both fail → raises
        with pytest.raises(GeneratorAgentError):
            agent.generate(GeneratorInput(grade=5, topic="Fractions"))

    def test_raises_on_wrong_correct_index(self):
        """Agent must raise when correct_index is out of bounds."""
        bad_output = {
            "explanation": {"text": "A fraction is a part of a whole number and shows equal division.", "grade": 5},
            "mcqs": [
                {
                    "question": "What is a fraction?",
                    "options": ["A part of a whole", "A large number", "An addition", "A subtraction"],
                    "correct_index": 9,   # INVALID — only 4 options (indices 0-3)
                },
                {"question": "Q2", "options": ["A", "B", "C", "D"], "correct_index": 1},
                {"question": "Q3", "options": ["A", "B", "C", "D"], "correct_index": 2},
            ],
            "teacher_notes": {
                "learning_objective": "Identify parts of a fraction.",
                "common_misconceptions": ["Confusion between numerator and denominator."],
            },
        }

        mock_client = MagicMock()
        mock_client.complete.return_value = json.dumps(bad_output)

        agent = GeneratorAgent(client=mock_client)

        with pytest.raises(GeneratorAgentError):
            agent.generate(GeneratorInput(grade=5, topic="Fractions"))


# ---------------------------------------------------------------------------
# Validator unit tests (no LLM call needed)
# ---------------------------------------------------------------------------

class TestValidatorV2:

    def test_valid_output_passes(self):
        valid = {
            "explanation": {
                "text": "A fraction represents a part of a whole. The denominator shows total parts.",
                "grade": 5,
            },
            "mcqs": [
                {"question": "Q1", "options": ["A", "B", "C", "D"], "correct_index": 0},
                {"question": "Q2", "options": ["A", "B", "C", "D"], "correct_index": 1},
                {"question": "Q3", "options": ["A", "B", "C", "D"], "correct_index": 2},
            ],
            "teacher_notes": {
                "learning_objective": "Identify numerator and denominator in a fraction.",
                "common_misconceptions": ["Confusing top and bottom numbers."],
            },
        }
        errors = validate_generator_output_v2(valid)
        assert errors == []

    def test_too_few_mcqs(self):
        data = {
            "explanation": {"text": "A " * 30, "grade": 5},
            "mcqs": [
                {"question": "Q1", "options": ["A", "B", "C", "D"], "correct_index": 0},
            ],
            "teacher_notes": {
                "learning_objective": "Identify something important here.",
                "common_misconceptions": ["Something."],
            },
        }
        errors = validate_generator_output_v2(data)
        assert any("MCQ count" in e for e in errors)

    def test_duplicate_options_flagged(self):
        data = {
            "explanation": {"text": "A " * 30, "grade": 5},
            "mcqs": [
                {"question": "Q1", "options": ["A", "A", "C", "D"], "correct_index": 0},
                {"question": "Q2", "options": ["A", "B", "C", "D"], "correct_index": 1},
                {"question": "Q3", "options": ["A", "B", "C", "D"], "correct_index": 2},
            ],
            "teacher_notes": {
                "learning_objective": "Identify something important here.",
                "common_misconceptions": ["Something."],
            },
        }
        errors = validate_generator_output_v2(data)
        assert any("duplicates" in e for e in errors)

    def test_missing_explanation_text(self):
        data = {
            "explanation": {"text": "Short", "grade": 5},   # < 50 chars
            "mcqs": [
                {"question": "Q1", "options": ["A", "B", "C", "D"], "correct_index": 0},
                {"question": "Q2", "options": ["A", "B", "C", "D"], "correct_index": 1},
                {"question": "Q3", "options": ["A", "B", "C", "D"], "correct_index": 2},
            ],
            "teacher_notes": {
                "learning_objective": "Identify something important here.",
                "common_misconceptions": ["Something."],
            },
        }
        errors = validate_generator_output_v2(data)
        assert any("explanation.text" in e for e in errors)

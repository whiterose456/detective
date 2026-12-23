"""Tests for Phase 6 evaluation framework, 3 mystery cases, and OpenAI adapter."""

import json
from pathlib import Path

import pytest

from detective.evaluation import CaseEvaluator
from detective.investigator import LLMError
from detective.investigator.openai_adapter import OpenAIInvestigatorLLM

CASES_DIR = Path(__file__).resolve().parent.parent / "cases"


def test_evaluate_all_three_cases(tmp_path: Path) -> None:
    evaluator = CaseEvaluator()
    suite = evaluator.evaluate_all(CASES_DIR, tmp_path)

    assert len(suite.cases) == 3
    by_id = {c.case_id: c for c in suite.cases}

    assert by_id["mansion-murder"].entity_recall == 1.0
    assert by_id["mansion-murder"].detected_contradictions == 0
    assert by_id["mansion-murder"].citation_accuracy == 1.0

    assert by_id["missing-alibi"].entity_recall == 1.0
    assert by_id["missing-alibi"].detected_contradictions == 1
    assert by_id["missing-alibi"].citation_accuracy == 1.0

    assert by_id["silent-witness"].entity_recall == 1.0
    assert by_id["silent-witness"].detected_contradictions == 1
    assert by_id["silent-witness"].reassessment_passed is True

    md = suite.to_markdown()
    assert "mansion-murder" in md
    assert "missing-alibi" in md
    assert "silent-witness" in md

    parsed_json = json.loads(suite.model_dump_json())
    assert len(parsed_json["cases"]) == 3


def test_openai_adapter_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(LLMError, match="OPENAI_API_KEY"):
        OpenAIInvestigatorLLM()

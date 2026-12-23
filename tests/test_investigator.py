"""Tests for Phase 5 AI Investigator, tool registry, and dynamic reassessment."""

import json
from pathlib import Path

import pytest

from detective.extraction import (
    ExtractionPipeline,
    RuleBasedClaimExtractor,
    RuleBasedEntityExtractor,
    RuleBasedEventExtractor,
)
from detective.investigator import (
    AIInvestigator,
    InvestigationToolRegistry,
    LLMError,
    LLMResponse,
    MockInvestigatorLLM,
    ToolCall,
    ToolError,
)
from detective.models import DocumentType, Entity, EntityType, EvidenceClaim, EvidenceDocument
from detective.storage import Database, EvidenceRepository


@pytest.fixture
def repo(tmp_path: Path) -> EvidenceRepository:
    db = Database(tmp_path / "phase5.db")
    db.initialize()
    r = EvidenceRepository(db)
    r.create_case("case-1", "Missing Laptop")
    r.create_case("case-2", "Other Case")
    r.add_document(
        EvidenceDocument(
            document_id="doc-1",
            case_id="case-1",
            name="interview.txt",
            document_type=DocumentType.INTERVIEW,
            content="Witness A: Daniel entered the office at 21:00.",
        )
    )
    r.add_document(
        EvidenceDocument(
            document_id="doc-other",
            case_id="case-2",
            name="other.txt",
            document_type=DocumentType.EMAIL,
            content="Secret from case 2.",
        )
    )
    r.add_entity(
        Entity(
            entity_id="ent-daniel",
            case_id="case-1",
            entity_type=EntityType.PERSON,
            canonical_name="Daniel",
        )
    )
    r.add_claim(
        EvidenceClaim(
            claim_id="cl-1",
            case_id="case-1",
            document_id="doc-1",
            statement="Daniel entered the office at 21:00.",
            speaker_or_source="Witness A",
            referenced_entity_ids=["ent-daniel"],
        )
    )
    return r


def test_tool_registry_validation_and_case_isolation(repo: EvidenceRepository) -> None:
    registry = InvestigationToolRegistry("case-1", repo)
    res = registry.execute("search_evidence", {"query": "Daniel"})
    assert len(res["documents"]) == 1
    assert res["documents"][0]["document_id"] == "doc-1"

    # Cross-case isolation: doc-other belongs to case-2
    with pytest.raises(ToolError, match="not found in case 'case-1'"):
        registry.execute("get_document", {"document_id": "doc-other"})

    # Invalid arguments
    with pytest.raises(ToolError, match="Invalid arguments"):
        registry.execute("search_evidence", {"query": ""})

    # Unknown tool
    with pytest.raises(ToolError, match="Unknown tool"):
        registry.execute("drop_tables", {})


def test_multi_tool_orchestration_and_followup(repo: EvidenceRepository) -> None:
    final_1 = json.dumps(
        {
            "answer": "Witness A reported Daniel entered at 21:00.",
            "attributed_claims": ["Witness A: Daniel entered the office at 21:00."],
            "cited_document_ids": ["doc-1"],
            "confidence_explanation": "Single unverified witness statement.",
        }
    )
    final_2 = json.dumps(
        {
            "answer": "No contradictions detected yet.",
            "cited_document_ids": ["doc-1"],
            "confidence_explanation": "Only one claim exists so far.",
        }
    )
    llm = MockInvestigatorLLM(
        [
            LLMResponse(tool_calls=[ToolCall(call_id="c1", tool_name="search_evidence", arguments={"query": "Daniel"})]),
            LLMResponse(tool_calls=[ToolCall(call_id="c2", tool_name="get_suspect_assessments", arguments={})]),
            LLMResponse(content=final_1),
            LLMResponse(tool_calls=[ToolCall(call_id="c3", tool_name="find_contradictions", arguments={})]),
            LLMResponse(content=final_2),
        ]
    )
    agent = AIInvestigator(case_id="case-1", llm=llm, repository=repo)

    ans1 = agent.ask("Who entered the office?")
    assert ans1.cited_document_ids == ["doc-1"]
    assert len(agent.state.tool_results) == 2

    ans2 = agent.ask("Are there any contradictions?")
    assert "No contradictions" in ans2.answer
    assert len(agent.state.tool_results) == 3


def test_fabricated_citation_rejected_and_abstention(repo: EvidenceRepository) -> None:
    bad_llm = MockInvestigatorLLM(
        [
            LLMResponse(
                content=json.dumps(
                    {
                        "answer": "Daniel is guilty.",
                        "cited_document_ids": ["doc-fabricated"],
                        "confidence_explanation": "Made up.",
                    }
                )
            )
        ]
    )
    agent = AIInvestigator(case_id="case-1", llm=bad_llm, repository=repo)
    with pytest.raises(LLMError, match="non-existent or out-of-case"):
        agent.ask("Who did it?")

    abstain_llm = MockInvestigatorLLM(
        [
            LLMResponse(
                content=json.dumps(
                    {
                        "answer": "Insufficient evidence to determine motive.",
                        "unknowns": ["No motive evidence in case file."],
                        "cited_document_ids": [],
                        "confidence_explanation": "Abstaining due to missing motive evidence.",
                        "abstained": True,
                    }
                )
            )
        ]
    )
    agent2 = AIInvestigator(case_id="case-1", llm=abstain_llm, repository=repo)
    ans = agent2.ask("What was the motive?")
    assert ans.abstained is True


def test_max_iterations_prevents_infinite_loop(repo: EvidenceRepository) -> None:
    loop_llm = MockInvestigatorLLM(
        [
            LLMResponse(tool_calls=[ToolCall(call_id="c1", tool_name="get_case_timeline", arguments={})]),
            LLMResponse(tool_calls=[ToolCall(call_id="c2", tool_name="get_case_timeline", arguments={})]),
        ]
    )
    agent = AIInvestigator(case_id="case-1", llm=loop_llm, repository=repo, max_iterations=2)
    with pytest.raises(LLMError, match="exceeded max_iterations"):
        agent.ask("Loop forever")


def test_dynamic_reassessment_on_new_evidence(repo: EvidenceRepository) -> None:
    llm = MockInvestigatorLLM([])
    agent = AIInvestigator(case_id="case-1", llm=llm, repository=repo)
    pipeline = ExtractionPipeline(
        entity_extractor=RuleBasedEntityExtractor(),
        claim_extractor=RuleBasedClaimExtractor(),
        event_extractor=RuleBasedEventExtractor(),
        repository=repo,
    )
    new_doc = EvidenceDocument(
        document_id="doc-2",
        case_id="case-1",
        name="alibi.txt",
        document_type=DocumentType.INTERVIEW,
        content="Witness B: Daniel Smith was at the downtown cafe.",
    )
    reassessment = agent.introduce_evidence(new_doc, pipeline)
    assert reassessment.new_document_id == "doc-2"
    assert reassessment.extracted_claims_count == 1
    assert reassessment.previous_report is not None
    assert len(reassessment.updated_report.findings) > len(reassessment.previous_report.findings)
    assert len(agent.state.previous_reports) == 2

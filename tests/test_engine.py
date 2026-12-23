"""Tests for Phase 4 Investigation Engine."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from detective.engine import (
    ContradictionDetector,
    EvidenceGraph,
    InvestigationEngine,
    TimelineReconstructor,
)
from detective.models import (
    DocumentType,
    Entity,
    EntityType,
    EvidenceClaim,
    EvidenceDocument,
    FindingCategory,
    TimelineEvent,
)
from detective.storage import Database, EvidenceRepository


@pytest.fixture
def repo(tmp_path: Path) -> EvidenceRepository:
    db = Database(tmp_path / "phase4.db")
    db.initialize()
    return EvidenceRepository(db)


def test_timeline_ordering_and_approximate_timestamps() -> None:
    t1 = datetime(2026, 12, 23, 20, 0, tzinfo=UTC)
    t2 = datetime(2026, 12, 23, 21, 0, tzinfo=UTC)
    e_late = TimelineEvent(
        event_id="evt-2", case_id="case-1", description="Left building", timestamp=t2, supporting_claim_ids=["c2"]
    )
    e_early = TimelineEvent(
        event_id="evt-1",
        case_id="case-1",
        description="Entered building",
        timestamp=t1,
        time_range_end=t2 + timedelta(minutes=15),
        supporting_claim_ids=["c1"],
    )
    e_undated = TimelineEvent(
        event_id="evt-3", case_id="case-1", description="Argued earlier that evening", timestamp=None
    )

    result = TimelineReconstructor().reconstruct([e_late, e_undated, e_early], [])
    assert [e.event_id for e in result.ordered_events] == ["evt-1", "evt-2"]
    assert [e.event_id for e in result.undated_events] == ["evt-3"]
    assert ("evt-1", "evt-2") in result.overlapping_pairs


def test_contradiction_detection_and_false_positive_avoidance() -> None:
    t_same = datetime(2026, 12, 23, 21, 0, tzinfo=UTC)
    t_diff = datetime(2026, 12, 23, 22, 30, tzinfo=UTC)
    daniel = Entity(
        entity_id="ent-daniel",
        case_id="case-1",
        entity_type=EntityType.PERSON,
        canonical_name="Daniel Smith",
    )

    c_office = EvidenceClaim(
        claim_id="c1",
        case_id="case-1",
        document_id="doc-1",
        statement="Daniel Smith was in the server room.",
        speaker_or_source="Witness A",
        referenced_entity_ids=["ent-daniel"],
        timestamp=t_same,
    )
    c_cafe = EvidenceClaim(
        claim_id="c2",
        case_id="case-1",
        document_id="doc-2",
        statement="Daniel Smith was at the downtown cafe.",
        speaker_or_source="Witness B",
        referenced_entity_ids=["ent-daniel"],
        timestamp=t_same,
    )
    c_later = EvidenceClaim(
        claim_id="c3",
        case_id="case-1",
        document_id="doc-3",
        statement="Daniel Smith was at home.",
        speaker_or_source="Witness C",
        referenced_entity_ids=["ent-daniel"],
        timestamp=t_diff,
    )

    contradictions = ContradictionDetector().detect([c_office, c_cafe, c_later], [daniel])
    assert len(contradictions) == 1
    assert set(contradictions[0].claim_ids) == {"c1", "c2"}
    assert contradictions[0].severity == "medium"


def test_evidence_graph_traversal() -> None:
    daniel = Entity(
        entity_id="ent-daniel", case_id="c1", entity_type=EntityType.PERSON, canonical_name="Daniel"
    )
    laptop = Entity(
        entity_id="ent-laptop", case_id="c1", entity_type=EntityType.OBJECT, canonical_name="Laptop"
    )
    claim = EvidenceClaim(
        claim_id="cl-1",
        case_id="c1",
        document_id="doc-1",
        statement="Daniel carried the Laptop.",
        speaker_or_source="Witness A",
        referenced_entity_ids=["ent-daniel", "ent-laptop"],
    )
    graph = EvidenceGraph([daniel, laptop], [claim], [])
    assert [e.entity_id for e in graph.neighbors("ent-daniel")] == ["ent-laptop"]
    assert graph.trace_to_documents("ent-daniel") == ["doc-1"]


def test_investigation_engine_report_and_insufficient_evidence(repo: EvidenceRepository) -> None:
    repo.create_case("case-empty", "Empty Case")
    engine = InvestigationEngine(repo)
    empty_report = engine.investigate("case-empty")
    assert empty_report.case_id == "case-empty"
    assert any("No claims" in q for q in empty_report.unresolved_questions)

    repo.create_case("case-full", "Missing Laptop")
    repo.add_document(
        EvidenceDocument(
            document_id="doc-1",
            case_id="case-full",
            name="interview.txt",
            document_type=DocumentType.INTERVIEW,
            content="Daniel entered at 21:00.",
        )
    )
    repo.add_entity(
        Entity(
            entity_id="ent-daniel",
            case_id="case-full",
            entity_type=EntityType.PERSON,
            canonical_name="Daniel",
        )
    )
    repo.add_claim(
        EvidenceClaim(
            claim_id="cl-1",
            case_id="case-full",
            document_id="doc-1",
            statement="Daniel entered the office at 21:00.",
            speaker_or_source="Witness A",
            referenced_entity_ids=["ent-daniel"],
            timestamp=datetime(2026, 12, 23, 21, 0, tzinfo=UTC),
        )
    )

    report = engine.investigate("case-full")
    assert report.case_id == "case-full"
    assert len(report.findings) == 1
    assert report.findings[0].category == FindingCategory.ATTRIBUTED_CLAIM
    assert len(report.suspects) == 1
    assert report.suspects[0].likelihood is None
    assert report.suspects[0].alibi_status == "none_provided"

"""Tests for EvidenceDocument and EvidenceClaim models."""

from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from detective.models import DocumentType, EvidenceClaim, EvidenceDocument


def test_create_valid_evidence_document() -> None:
    doc = EvidenceDocument(
        document_id="doc-001",
        case_id="case-missing-laptop",
        name="Witness A Interview",
        document_type=DocumentType.INTERVIEW,
        content="Witness A stated: 'I saw Daniel enter the office at 9:00 PM.'",
        source_metadata={"interviewer": "Det. Morales", "format": "transcript"},
    )
    assert doc.document_id == "doc-001"
    assert doc.document_type == DocumentType.INTERVIEW
    assert doc.created_at.tzinfo is not None


def test_evidence_document_missing_required_fields() -> None:
    with pytest.raises(ValidationError):
        EvidenceDocument(
            document_id="doc-001",
            case_id="case-001",
            name="Incomplete",
            document_type=DocumentType.EMAIL,
            # missing content
        )  # type: ignore[call-arg]


def test_evidence_document_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        EvidenceDocument(
            document_id="doc-002",
            case_id="case-001",
            name="CCTV Log",
            document_type=DocumentType.CCTV_REPORT,
            content="Camera 2 offline.",
            created_at=datetime(2026, 12, 18, 21, 0, 0),
        )


def test_claim_preserves_source_and_is_not_auto_verified() -> None:
    ts = datetime(2026, 12, 18, 21, 0, 0, tzinfo=UTC)
    claim = EvidenceClaim(
        claim_id="claim-001",
        case_id="case-missing-laptop",
        document_id="doc-001",
        statement="Daniel entered the building at 9:00 PM.",
        speaker_or_source="Witness A",
        referenced_entity_ids=["ent-daniel", "ent-building"],
        timestamp=ts,
        confidence=0.92,
    )
    assert claim.document_id == "doc-001"
    assert claim.speaker_or_source == "Witness A"
    assert claim.is_verified is False
    assert claim.confidence == 0.92


def test_conflicting_claims_can_coexist() -> None:
    t1 = datetime(2026, 12, 18, 21, 0, 0, tzinfo=UTC)
    claim_a = EvidenceClaim(
        claim_id="claim-a",
        case_id="case-001",
        document_id="doc-001",
        statement="Daniel entered the building at 9:00 PM.",
        speaker_or_source="Witness A",
        timestamp=t1,
    )
    claim_b = EvidenceClaim(
        claim_id="claim-b",
        case_id="case-001",
        document_id="doc-002",
        statement="Daniel was at the downtown cafe at 9:00 PM.",
        speaker_or_source="Witness B",
        timestamp=t1,
    )
    assert claim_a.claim_id != claim_b.claim_id
    assert claim_a.is_verified is False
    assert claim_b.is_verified is False


def test_claim_invalid_confidence_and_time_range() -> None:
    t1 = datetime(2026, 12, 18, 21, 0, 0, tzinfo=UTC)
    with pytest.raises(ValidationError):
        EvidenceClaim(
            claim_id="claim-bad-conf",
            case_id="case-001",
            document_id="doc-001",
            statement="Some claim",
            speaker_or_source="Witness A",
            confidence=1.5,
        )

    with pytest.raises(ValidationError, match="time_range_end"):
        EvidenceClaim(
            claim_id="claim-bad-range",
            case_id="case-001",
            document_id="doc-001",
            statement="Some claim",
            speaker_or_source="Witness A",
            timestamp=t1,
            time_range_end=t1 - timedelta(minutes=10),
        )

    with pytest.raises(ValidationError, match="without a start timestamp"):
        EvidenceClaim(
            claim_id="claim-end-only",
            case_id="case-001",
            document_id="doc-001",
            statement="Some claim",
            speaker_or_source="Witness A",
            time_range_end=t1,
        )

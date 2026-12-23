"""Tests for SQLite database, repository operations, and provenance."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from detective.models import DocumentType, Entity, EntityType, EvidenceClaim, EvidenceDocument
from detective.storage import Database, EvidenceRepository, RepositoryError


@pytest.fixture
def repo(tmp_path: Path) -> EvidenceRepository:
    db = Database(tmp_path / "detective.db")
    db.initialize()
    return EvidenceRepository(db)


def test_multiple_cases_and_document_retrieval(repo: EvidenceRepository) -> None:
    repo.create_case("case-1", "Missing Laptop")
    repo.create_case("case-2", "Locked Office")
    assert len(repo.list_cases()) == 2

    doc1 = EvidenceDocument(
        document_id="doc-1",
        case_id="case-1",
        name="interview.txt",
        document_type=DocumentType.INTERVIEW,
        content="Daniel was seen at 9 PM.",
    )
    doc2 = EvidenceDocument(
        document_id="doc-2",
        case_id="case-2",
        name="email.txt",
        document_type=DocumentType.EMAIL,
        content="Meeting moved to 10 AM.",
    )
    repo.add_document(doc1)
    repo.add_document(doc2)

    assert len(repo.list_documents_by_case("case-1")) == 1
    assert repo.get_document("doc-1") is not None
    assert repo.delete_case("case-1") is True
    assert repo.get_document("doc-1") is None
    assert len(repo.list_documents_by_case("case-2")) == 1


def test_duplicate_document_handling(repo: EvidenceRepository) -> None:
    repo.create_case("case-1", "Missing Laptop")
    doc = EvidenceDocument(
        document_id="doc-dup",
        case_id="case-1",
        name="log.txt",
        document_type=DocumentType.CCTV_REPORT,
        content="Camera 1 active.",
    )
    repo.add_document(doc)

    with pytest.raises(RepositoryError, match="Duplicate document_id"):
        repo.add_document(doc, on_duplicate="error")

    skipped = repo.add_document(doc, on_duplicate="skip")
    assert skipped.document_id == "doc-dup"


def test_referential_integrity_and_cross_case_validation(repo: EvidenceRepository) -> None:
    repo.create_case("case-1", "Case 1")
    repo.create_case("case-2", "Case 2")

    doc1 = EvidenceDocument(
        document_id="doc-1",
        case_id="case-1",
        name="note.txt",
        document_type=DocumentType.OTHER,
        content="Note",
    )
    repo.add_document(doc1)

    ent_other_case = Entity(
        entity_id="ent-2",
        case_id="case-2",
        entity_type=EntityType.PERSON,
        canonical_name="Alice",
    )
    repo.add_entity(ent_other_case)

    bad_claim = EvidenceClaim(
        claim_id="claim-bad",
        case_id="case-1",
        document_id="doc-1",
        statement="Alice was there.",
        speaker_or_source="Witness",
        referenced_entity_ids=["ent-2"],
    )
    with pytest.raises(RepositoryError, match="belongs to case 'case-2'"):
        repo.add_claim(bad_claim)


def test_provenance_preservation_and_queries(repo: EvidenceRepository) -> None:
    repo.create_case("case-1", "Missing Laptop")
    doc = EvidenceDocument(
        document_id="doc-1",
        case_id="case-1",
        name="cctv.pdf",
        document_type=DocumentType.CCTV_REPORT,
        content="Daniel entered at 21:00.",
    )
    repo.add_document(doc)

    daniel = Entity(
        entity_id="ent-daniel",
        case_id="case-1",
        entity_type=EntityType.PERSON,
        canonical_name="Daniel Reyes",
    )
    repo.add_entity(daniel)

    claim = EvidenceClaim(
        claim_id="claim-1",
        case_id="case-1",
        document_id="doc-1",
        statement="Daniel entered at 21:00.",
        speaker_or_source="Witness A",
        referenced_entity_ids=["ent-daniel"],
        timestamp=datetime(2026, 12, 23, 21, 0, tzinfo=UTC),
    )
    repo.add_claim(claim, page_number=2, char_start=15, char_end=39)

    prov = repo.get_claim_provenance("claim-1")
    assert prov is not None
    assert prov["document_id"] == "doc-1"
    assert prov["speaker_or_source"] == "Witness A"
    assert prov["page_number"] == 2
    assert prov["char_start"] == 15
    assert prov["char_end"] == 39
    assert prov["is_verified"] is False

    assert len(repo.list_claims_by_document("doc-1")) == 1
    assert len(repo.list_claims_by_entity("ent-daniel")) == 1


def test_transaction_rollback(tmp_path: Path) -> None:
    db = Database(tmp_path / "rollback.db")
    db.initialize()
    repo = EvidenceRepository(db)

    with pytest.raises(RuntimeError, match="boom"):
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO cases (case_id, title, description, created_at) VALUES (?, ?, ?, ?)",
                ("case-x", "Temp", None, datetime.now(UTC).isoformat()),
            )
            raise RuntimeError("boom")

    assert repo.get_case("case-x") is None

"""Tests for Phase 3 entity, claim, and event extraction, resolution, and persistence."""

from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from detective.extraction import (
    EntityResolver,
    ExtractedEntity,
    ExtractionError,
    ExtractionPipeline,
    LLMClaimExtractor,
    LLMEntityExtractor,
    RuleBasedClaimExtractor,
    RuleBasedEntityExtractor,
    RuleBasedEventExtractor,
    normalize_name,
)
from detective.models import DocumentType, Entity, EntityType, EvidenceDocument, VerificationStatus
from detective.storage import Database, EvidenceRepository


@pytest.fixture
def repo(tmp_path: Path) -> EvidenceRepository:
    db = Database(tmp_path / "phase3.db")
    db.initialize()
    r = EvidenceRepository(db)
    r.create_case("case-001", "The Missing Laptop")
    return r


def test_entity_normalization_and_ambiguous_resolution() -> None:
    assert normalize_name("Mr. Daniel Smith") == "daniel smith"
    assert normalize_name("Dr. Alice Vance.") == "alice vance"

    resolver = EntityResolver()
    e1 = Entity(
        entity_id="ent-1",
        case_id="case-001",
        entity_type=EntityType.PERSON,
        canonical_name="Daniel Smith",
        aliases=["Dan", "Mr. Smith"],
    )
    e2 = Entity(
        entity_id="ent-2",
        case_id="case-001",
        entity_type=EntityType.PERSON,
        canonical_name="David Smith",
        aliases=["Mr. Smith"],
    )

    # Exact alias match against single entity
    matched, candidates = resolver.resolve(
        ExtractedEntity(canonical_name="Dan", entity_type=EntityType.PERSON), [e1]
    )
    assert matched is not None
    assert matched.entity_id == "ent-1"

    # Ambiguous match ("Mr. Smith" matches both e1 and e2) -> never auto-merged
    matched_ambig, candidates_ambig = resolver.resolve(
        ExtractedEntity(canonical_name="Mr. Smith", entity_type=EntityType.PERSON), [e1, e2]
    )
    assert matched_ambig is None
    assert len(candidates_ambig) == 2

    # Explicit merge preserves all aliases
    merged = resolver.merge_entities(e1, e2)
    assert "David Smith" in merged.aliases
    assert "Dan" in merged.aliases


def test_rule_based_extraction_preserves_offsets_and_approximate_times(
    repo: EvidenceRepository,
) -> None:
    content = (
        "Witness A: Daniel Smith entered the office around 9 PM.\n"
        "Witness B: Daniel Smith left an hour later at 2026-12-23T22:00:00Z."
    )
    doc = EvidenceDocument(
        document_id="doc-1",
        case_id="case-001",
        name="interviews.txt",
        document_type=DocumentType.INTERVIEW,
        content=content,
        source_metadata={"pages": [{"page": 1, "char_start": 0, "char_end": len(content)}]},
    )
    repo.add_document(doc)

    pipeline = ExtractionPipeline(
        entity_extractor=RuleBasedEntityExtractor(),
        claim_extractor=RuleBasedClaimExtractor(),
        event_extractor=RuleBasedEventExtractor(),
        repository=repo,
    )
    result = pipeline.process_document(doc)

    assert len(result.entities) == 1
    assert result.entities[0].canonical_name == "Daniel Smith"
    assert len(result.claims) == 2
    assert all(c.is_verified is False for c in result.claims)

    # Verify exact quotation & character offsets
    prov0 = repo.get_claim_provenance(result.claims[0].claim_id)
    assert prov0 is not None
    assert prov0["page_number"] == 1
    assert content[prov0["char_start"] : prov0["char_end"]] == result.claims[0].statement

    # Approximate time ("around 9 PM") must NOT fabricate a timestamp
    assert result.events[0].timestamp is None
    assert result.events[0].verification_status == VerificationStatus.UNVERIFIED
    # Explicit ISO timestamp IS parsed
    assert result.events[1].timestamp is not None


def test_multi_document_extraction_and_idempotency(repo: EvidenceRepository) -> None:
    doc1 = EvidenceDocument(
        document_id="doc-1",
        case_id="case-001",
        name="doc1.txt",
        document_type=DocumentType.INTERVIEW,
        content="Witness A: Daniel Smith was in the lab.",
    )
    doc2 = EvidenceDocument(
        document_id="doc-2",
        case_id="case-001",
        name="doc2.txt",
        document_type=DocumentType.EMAIL,
        content="Security: Daniel Smith badged in at 2026-12-23T20:55:00Z.",
    )
    repo.add_document(doc1)
    repo.add_document(doc2)

    pipeline = ExtractionPipeline(
        entity_extractor=RuleBasedEntityExtractor(),
        claim_extractor=RuleBasedClaimExtractor(),
        event_extractor=RuleBasedEventExtractor(),
        repository=repo,
    )
    res1 = pipeline.process_document(doc1)
    res2 = pipeline.process_document(doc2)
    # Re-running doc1 should not create duplicate entities or claims
    pipeline.process_document(doc1)

    assert len(repo.list_entities_by_case("case-001")) == 1
    assert len(repo.list_claims_by_document("doc-1")) == 1
    assert len(repo.list_claims_by_document("doc-2")) == 1
    assert len(res1.entities) == 1
    assert len(res2.entities) == 0  # resolved to existing Daniel Smith


class _BadLLMClient:
    def extract_structured(
        self, *, system_prompt: str, user_prompt: str, response_model: type[BaseModel]
    ) -> dict[str, Any]:
        return {"entities": [{"canonical_name": ""}]}  # invalid empty name & missing entity_type


def test_llm_extractor_rejects_invalid_output() -> None:
    doc = EvidenceDocument(
        document_id="doc-x",
        case_id="case-001",
        name="x.txt",
        document_type=DocumentType.OTHER,
        content="Some text.",
    )
    extractor = LLMEntityExtractor(_BadLLMClient())
    with pytest.raises(ExtractionError, match="Invalid entity extraction output"):
        extractor.extract(doc)

    claim_extractor = LLMClaimExtractor(_BadLLMClient())
    assert claim_extractor.extract(doc) == []  # default empty list when key missing

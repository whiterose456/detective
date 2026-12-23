"""End-to-end extraction pipeline integrating extractors, resolution, and persistence."""

import hashlib
from dataclasses import dataclass, field

from detective.extraction.base import (
    ClaimExtractor,
    EntityExtractor,
    EventExtractor,
    ExtractedEntity,
    ExtractionError,
)
from detective.extraction.resolution import EntityResolver, normalize_name
from detective.models.entities import Entity
from detective.models.events import TimelineEvent, VerificationStatus
from detective.models.evidence import EvidenceClaim, EvidenceDocument
from detective.storage.repository import EvidenceRepository


def _stable_id(prefix: str, *parts: str) -> str:
    payload = "\0".join(parts).encode("utf-8")
    return f"{prefix}-{hashlib.sha256(payload).hexdigest()[:16]}"


@dataclass
class ExtractionResult:
    """Result of running the extraction pipeline on a single EvidenceDocument."""

    entities: list[Entity] = field(default_factory=list)
    claims: list[EvidenceClaim] = field(default_factory=list)
    events: list[TimelineEvent] = field(default_factory=list)
    ambiguous_entities: list[tuple[ExtractedEntity, list[Entity]]] = field(default_factory=list)


class ExtractionPipeline:
    """Coordinates entity, claim, and event extraction with repository persistence."""

    def __init__(
        self,
        *,
        entity_extractor: EntityExtractor,
        claim_extractor: ClaimExtractor,
        event_extractor: EventExtractor,
        repository: EvidenceRepository,
        resolver: EntityResolver | None = None,
    ) -> None:
        self.entity_extractor = entity_extractor
        self.claim_extractor = claim_extractor
        self.event_extractor = event_extractor
        self.repository = repository
        self.resolver = resolver or EntityResolver()

    def process_document(self, document: EvidenceDocument) -> ExtractionResult:
        """Extract entities, claims, and events from a document and persist them."""
        extracted_entities = self.entity_extractor.extract(document)
        extracted_claims = self.claim_extractor.extract(document)
        extracted_events = self.event_extractor.extract(document, extracted_claims)

        existing_entities = self.repository.list_entities_by_case(document.case_id)
        name_to_entity_id: dict[str, str] = {}
        persisted_entities: list[Entity] = []
        ambiguous: list[tuple[ExtractedEntity, list[Entity]]] = []

        for ext_ent in extracted_entities:
            matched, candidates = self.resolver.resolve(ext_ent, existing_entities)
            if matched is not None:
                name_to_entity_id[normalize_name(ext_ent.canonical_name)] = matched.entity_id
                continue
            if len(candidates) > 1:
                ambiguous.append((ext_ent, candidates))
                continue

            ent_id = _stable_id(
                "ent", document.case_id, str(ext_ent.entity_type), normalize_name(ext_ent.canonical_name)
            )
            entity = Entity(
                entity_id=ent_id,
                case_id=document.case_id,
                entity_type=ext_ent.entity_type,
                canonical_name=ext_ent.canonical_name,
                aliases=ext_ent.aliases,
                description=ext_ent.description,
            )
            if self.repository.get_entity(ent_id) is None:
                self.repository.add_entity(entity)
            existing_entities.append(entity)
            persisted_entities.append(entity)
            name_to_entity_id[normalize_name(ext_ent.canonical_name)] = ent_id

        persisted_claims: list[EvidenceClaim] = []
        for idx, ext_claim in enumerate(extracted_claims):
            if ext_claim.char_start is not None and ext_claim.char_end is not None:
                if ext_claim.char_end > len(document.content) or ext_claim.char_start > ext_claim.char_end:
                    raise ExtractionError(
                        f"Invalid character offsets ({ext_claim.char_start}, {ext_claim.char_end}) "
                        f"for document '{document.document_id}'."
                    )

            ref_ids = [
                name_to_entity_id[normalize_name(n)]
                for n in ext_claim.referenced_entity_names
                if normalize_name(n) in name_to_entity_id
            ]
            claim_id = _stable_id(
                "claim",
                document.case_id,
                document.document_id,
                str(idx),
                ext_claim.speaker_or_source,
                ext_claim.statement,
            )
            claim = EvidenceClaim(
                claim_id=claim_id,
                case_id=document.case_id,
                document_id=document.document_id,
                statement=ext_claim.statement,
                speaker_or_source=ext_claim.speaker_or_source,
                referenced_entity_ids=ref_ids,
                timestamp=ext_claim.timestamp,
                time_range_end=ext_claim.time_range_end,
                confidence=ext_claim.confidence,
                is_verified=False,
            )
            if self.repository.get_claim(claim_id) is None:
                self.repository.add_claim(
                    claim,
                    page_number=ext_claim.page_number,
                    char_start=ext_claim.char_start,
                    char_end=ext_claim.char_end,
                )
            persisted_claims.append(claim)

        events: list[TimelineEvent] = []
        for idx, ext_evt in enumerate(extracted_events):
            claim_ids = [
                persisted_claims[i].claim_id
                for i in ext_evt.supporting_claim_indices
                if 0 <= i < len(persisted_claims)
            ]
            rel_ids = [
                name_to_entity_id[normalize_name(n)]
                for n in ext_evt.participant_names
                if normalize_name(n) in name_to_entity_id
            ]
            evt_id = _stable_id(
                "evt", document.case_id, document.document_id, str(idx), ext_evt.description
            )
            events.append(
                TimelineEvent(
                    event_id=evt_id,
                    case_id=document.case_id,
                    description=ext_evt.description,
                    related_entity_ids=rel_ids,
                    timestamp=ext_evt.timestamp,
                    time_range_end=ext_evt.time_range_end,
                    supporting_claim_ids=claim_ids,
                    verification_status=VerificationStatus.UNVERIFIED,
                    confidence=ext_evt.confidence,
                )
            )

        return ExtractionResult(
            entities=persisted_entities,
            claims=persisted_claims,
            events=events,
            ambiguous_entities=ambiguous,
        )

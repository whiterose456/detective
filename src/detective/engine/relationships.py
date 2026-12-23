"""In-memory relationship graph connecting entities, claims, events, and documents."""

from collections import defaultdict

from detective.models.entities import Entity
from detective.models.events import TimelineEvent
from detective.models.evidence import EvidenceClaim


class EvidenceGraph:
    """Graph-oriented view of entity, claim, event, and document connections."""

    def __init__(
        self,
        entities: list[Entity],
        claims: list[EvidenceClaim],
        events: list[TimelineEvent],
    ) -> None:
        self.entities: dict[str, Entity] = {e.entity_id: e for e in entities}
        self._entity_claims: dict[str, list[EvidenceClaim]] = defaultdict(list)
        self._entity_events: dict[str, list[TimelineEvent]] = defaultdict(list)
        self._neighbors: dict[str, set[str]] = defaultdict(set)
        self._entity_documents: dict[str, set[str]] = defaultdict(set)

        for claim in claims:
            for eid in claim.referenced_entity_ids:
                self._entity_claims[eid].append(claim)
                self._entity_documents[eid].add(claim.document_id)
                for other_eid in claim.referenced_entity_ids:
                    if other_eid != eid:
                        self._neighbors[eid].add(other_eid)

        for event in events:
            for eid in event.related_entity_ids:
                self._entity_events[eid].append(event)
                for other_eid in event.related_entity_ids:
                    if other_eid != eid:
                        self._neighbors[eid].add(other_eid)

    def neighbors(self, entity_id: str) -> list[Entity]:
        """Return all entities connected to entity_id via shared claims or events."""
        return [
            self.entities[nid]
            for nid in sorted(self._neighbors.get(entity_id, set()))
            if nid in self.entities
        ]

    def claims_for(self, entity_id: str) -> list[EvidenceClaim]:
        """Return all claims referencing entity_id."""
        return list(self._entity_claims.get(entity_id, []))

    def events_for(self, entity_id: str) -> list[TimelineEvent]:
        """Return all timeline events involving entity_id."""
        return list(self._entity_events.get(entity_id, []))

    def trace_to_documents(self, entity_id: str) -> list[str]:
        """Return sorted document IDs that mention entity_id."""
        return sorted(self._entity_documents.get(entity_id, set()))

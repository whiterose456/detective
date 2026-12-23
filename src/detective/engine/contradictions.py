"""Deterministic contradiction detection across attributed claims."""

import re

from detective.models.entities import Entity, EntityType
from detective.models.evidence import EvidenceClaim
from detective.models.investigation import Contradiction

_LOCATION_RE = re.compile(r"\b(?:at|in|inside|near)\s+(?:the\s+)?([a-z0-9][a-z0-9\s]{1,30}?)(?:\.|,|\bat\b|\bon\b|$)", re.IGNORECASE)
_NEGATION_PAIRS = [
    ("entered", "did not enter"),
    ("entered", "never entered"),
    ("was present", "was not present"),
    ("left", "stayed"),
]


def _times_overlap(c1: EvidenceClaim, c2: EvidenceClaim) -> bool:
    if c1.timestamp is None or c2.timestamp is None:
        return False
    c1_end = c1.time_range_end or c1.timestamp
    c2_end = c2.time_range_end or c2.timestamp
    return c1.timestamp <= c2_end and c2.timestamp <= c1_end


def _extract_location(statement: str) -> str | None:
    match = _LOCATION_RE.search(statement)
    if not match:
        return None
    return " ".join(match.group(1).strip().lower().split())


class ContradictionDetector:
    """Identifies potential and confirmed conflicts between claims."""

    def detect(
        self,
        claims: list[EvidenceClaim],
        entities: list[Entity],
    ) -> list[Contradiction]:
        person_ids = {e.entity_id for e in entities if e.entity_type == EntityType.PERSON}
        contradictions: list[Contradiction] = []
        counter = 0

        for i in range(len(claims)):
            for j in range(i + 1, len(claims)):
                c1, c2 = claims[i], claims[j]
                shared_people = (set(c1.referenced_entity_ids) & set(c2.referenced_entity_ids)) & person_ids
                if not shared_people:
                    continue

                if not _times_overlap(c1, c2):
                    continue

                s1_lower = c1.statement.lower()
                s2_lower = c2.statement.lower()

                # Check direct negation / incompatible action pairs
                negation_hit = any(
                    (pos in s1_lower and neg in s2_lower) or (pos in s2_lower and neg in s1_lower)
                    for pos, neg in _NEGATION_PAIRS
                )
                if negation_hit:
                    counter += 1
                    contradictions.append(
                        Contradiction(
                            contradiction_id=f"contra-{counter:03d}",
                            description=(
                                f"Incompatible action claims at overlapping time: "
                                f"'{c1.statement}' ({c1.speaker_or_source}) vs. "
                                f"'{c2.statement}' ({c2.speaker_or_source})."
                            ),
                            claim_ids=[c1.claim_id, c2.claim_id],
                            severity="high",
                        )
                    )
                    continue

                # Check different reported locations for the same person at overlapping time
                loc1 = _extract_location(c1.statement)
                loc2 = _extract_location(c2.statement)
                if loc1 and loc2 and loc1 != loc2:
                    counter += 1
                    contradictions.append(
                        Contradiction(
                            contradiction_id=f"contra-{counter:03d}",
                            description=(
                                f"Potential location inconsistency ({loc1} vs. {loc2}): "
                                f"'{c1.statement}' ({c1.speaker_or_source}) vs. "
                                f"'{c2.statement}' ({c2.speaker_or_source})."
                            ),
                            claim_ids=[c1.claim_id, c2.claim_id],
                            severity="medium",
                        )
                    )

        return contradictions

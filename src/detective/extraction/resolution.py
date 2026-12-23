"""Entity resolution, normalization, and explicit merging."""

import re

from detective.extraction.base import ExtractedEntity, ExtractionError
from detective.models.entities import Entity

_HONORIFICS = re.compile(r"^(mr|mrs|ms|miss|dr|prof|det|lt|sgt)\.?\s+", re.IGNORECASE)
_WHITESPACE = re.compile(r"\s+")


def normalize_name(name: str) -> str:
    """Normalize an entity name for comparison without mutating original mentions."""
    cleaned = name.strip()
    cleaned = _HONORIFICS.sub("", cleaned)
    cleaned = re.sub(r"[^\w\s]", "", cleaned)
    cleaned = _WHITESPACE.sub(" ", cleaned).strip().lower()
    return cleaned


class EntityResolver:
    """Resolves extracted entities against existing case entities safely.

    Ambiguous matches are never auto-merged.
    """

    def find_candidates(
        self, extracted: ExtractedEntity, existing: list[Entity]
    ) -> list[Entity]:
        """Return all existing entities of the same type that match by alias or normalized name."""
        target_names = {normalize_name(extracted.canonical_name)} | {
            normalize_name(a) for a in extracted.aliases
        }
        target_names.discard("")

        candidates: list[Entity] = []
        for entity in existing:
            if entity.entity_type != extracted.entity_type:
                continue
            existing_names = {normalize_name(entity.canonical_name)} | {
                normalize_name(a) for a in entity.aliases
            }
            if target_names & existing_names:
                candidates.append(entity)
        return candidates

    def resolve(
        self, extracted: ExtractedEntity, existing: list[Entity]
    ) -> tuple[Entity | None, list[Entity]]:
        """Resolve an extracted entity.

        Returns:
            (matched_entity, candidates)
            - If exactly 1 candidate matches, returns (candidate, [candidate]).
            - If 0 or >1 candidates match (ambiguous), returns (None, candidates).
        """
        candidates = self.find_candidates(extracted, existing)
        if len(candidates) == 1:
            return candidates[0], candidates
        return None, candidates

    @staticmethod
    def merge_entities(primary: Entity, duplicate: Entity) -> Entity:
        """Explicitly merge a duplicate Entity into primary, preserving all aliases."""
        if primary.case_id != duplicate.case_id:
            raise ExtractionError(
                f"Cannot merge entities across cases: '{primary.case_id}' vs '{duplicate.case_id}'."
            )
        if primary.entity_type != duplicate.entity_type:
            raise ExtractionError(
                f"Cannot merge entities of different types: '{primary.entity_type}' vs '{duplicate.entity_type}'."
            )

        merged_aliases = list(primary.aliases)
        for name in [duplicate.canonical_name, *duplicate.aliases]:
            if name != primary.canonical_name and name not in merged_aliases:
                merged_aliases.append(name)

        return primary.model_copy(update={"aliases": merged_aliases})

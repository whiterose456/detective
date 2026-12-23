"""Deterministic, rule-based extractors for testing and API-free pipelines."""

import re
from datetime import UTC, datetime

from detective.extraction.base import (
    ClaimExtractor,
    EntityExtractor,
    EventExtractor,
    ExtractedClaim,
    ExtractedEntity,
    ExtractedEvent,
)
from detective.models.entities import EntityType
from detective.models.evidence import EvidenceDocument

_SPEAKER_LINE_RE = re.compile(r"^(?P<speaker>[A-Z][A-Za-z0-9 ._-]{1,40}):\s*(?P<quote>.+)$", re.MULTILINE)
_ISO_TS_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2}))\b")
_APPROX_TIME_RE = re.compile(
    r"\b(around\s+\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm)?|an hour later|a few minutes later|earlier that evening)\b",
    re.IGNORECASE,
)
_PROPER_NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b")


def _page_for_offset(document: EvidenceDocument, char_start: int) -> int | None:
    pages = document.source_metadata.get("pages")
    if not isinstance(pages, list):
        return None
    for page_info in pages:
        if (
            isinstance(page_info, dict)
            and page_info.get("char_start", -1) <= char_start <= page_info.get("char_end", -1)
        ):
            page = page_info.get("page")
            return int(page) if page is not None else None
    return None


class RuleBasedEntityExtractor(EntityExtractor):
    """Extracts candidate person entities from proper-noun mentions."""

    def extract(self, document: EvidenceDocument) -> list[ExtractedEntity]:
        seen: dict[str, ExtractedEntity] = {}
        for match in _PROPER_NAME_RE.finditer(document.content):
            name = match.group(1).strip()
            if name not in seen:
                seen[name] = ExtractedEntity(
                    canonical_name=name,
                    entity_type=EntityType.PERSON,
                    aliases=[],
                    confidence=0.7,
                    mentions=[name],
                )
        return list(seen.values())


class RuleBasedClaimExtractor(ClaimExtractor):
    """Extracts attributed 'Speaker: statement' claims with exact character offsets."""

    def extract(self, document: EvidenceDocument) -> list[ExtractedClaim]:
        claims: list[ExtractedClaim] = []
        for match in _SPEAKER_LINE_RE.finditer(document.content):
            speaker = match.group("speaker").strip()
            quote = match.group("quote").strip()
            char_start = match.start("quote")
            char_end = match.end("quote")
            page_number = _page_for_offset(document, char_start)

            ts: datetime | None = None
            iso_match = _ISO_TS_RE.search(quote)
            if iso_match:
                raw_ts = iso_match.group(1).replace("Z", "+00:00")
                ts = datetime.fromisoformat(raw_ts)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=UTC)

            entity_names = [m.group(1).strip() for m in _PROPER_NAME_RE.finditer(quote)]
            claims.append(
                ExtractedClaim(
                    statement=quote,
                    speaker_or_source=speaker,
                    referenced_entity_names=entity_names,
                    timestamp=ts,
                    confidence=0.8,
                    char_start=char_start,
                    char_end=char_end,
                    page_number=page_number,
                )
            )
        return claims


class RuleBasedEventExtractor(EventExtractor):
    """Extracts timeline events from claims without fabricating approximate timestamps."""

    def extract(
        self, document: EvidenceDocument, claims: list[ExtractedClaim]
    ) -> list[ExtractedEvent]:
        events: list[ExtractedEvent] = []
        for idx, claim in enumerate(claims):
            approx_match = _APPROX_TIME_RE.search(claim.statement)
            time_expr = approx_match.group(1) if approx_match else None
            events.append(
                ExtractedEvent(
                    description=claim.statement,
                    participant_names=list(claim.referenced_entity_names),
                    timestamp=claim.timestamp,
                    time_range_end=claim.time_range_end,
                    time_expression=time_expr,
                    supporting_claim_indices=[idx],
                    confidence=claim.confidence,
                )
            )
        return events

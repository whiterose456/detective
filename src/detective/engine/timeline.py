"""Deterministic timeline reconstruction for Detective AI."""

from dataclasses import dataclass, field

from detective.models.events import TimelineEvent
from detective.models.evidence import EvidenceClaim


@dataclass
class TimelineResult:
    """Result of reconstructing a case timeline."""

    ordered_events: list[TimelineEvent] = field(default_factory=list)
    undated_events: list[TimelineEvent] = field(default_factory=list)
    overlapping_pairs: list[tuple[str, str]] = field(default_factory=list)
    event_documents: dict[str, list[str]] = field(default_factory=dict)


class TimelineReconstructor:
    """Sorts events chronologically while preserving timestamp uncertainty."""

    def reconstruct(
        self,
        events: list[TimelineEvent],
        claims: list[EvidenceClaim],
    ) -> TimelineResult:
        claim_by_id = {c.claim_id: c for c in claims}

        dated: list[TimelineEvent] = []
        undated: list[TimelineEvent] = []
        event_docs: dict[str, list[str]] = {}

        for event in events:
            docs = sorted(
                {
                    claim_by_id[cid].document_id
                    for cid in event.supporting_claim_ids
                    if cid in claim_by_id
                }
            )
            event_docs[event.event_id] = docs
            if event.timestamp is not None:
                dated.append(event)
            else:
                undated.append(event)

        dated.sort(key=lambda e: (e.timestamp, e.time_range_end or e.timestamp))  # type: ignore[arg-type, return-value]

        overlaps: list[tuple[str, str]] = []
        for i in range(len(dated)):
            e1 = dated[i]
            e1_start = e1.timestamp
            e1_end = e1.time_range_end or e1.timestamp
            assert e1_start is not None and e1_end is not None
            for j in range(i + 1, len(dated)):
                e2 = dated[j]
                e2_start = e2.timestamp
                e2_end = e2.time_range_end or e2.timestamp
                assert e2_start is not None and e2_end is not None
                if e2_start <= e1_end and e1_start <= e2_end:
                    overlaps.append((e1.event_id, e2.event_id))

        return TimelineResult(
            ordered_events=dated,
            undated_events=undated,
            overlapping_pairs=overlaps,
            event_documents=event_docs,
        )

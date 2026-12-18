# Detective AI — Data Model Design

This document describes the core Pydantic data models in `src/detective/models/` and the epistemic principles behind them.

## Epistemic Hierarchy

A central goal of Detective AI is to avoid conflating raw evidence, witness statements, inferred events, and verified facts:

1. **Original Evidence (`EvidenceDocument`)**
   - Immutable record of the raw source material (interview transcript, email, chat log, CCTV report, incident report).
   - Preserves `document_id`, `case_id`, `document_type`, `content`, `source_metadata`, and `created_at`.
2. **Attributed Claims (`EvidenceClaim`)**
   - Something asserted by a specific `speaker_or_source` within a `document_id`.
   - **Never automatically treated as a verified fact** (`is_verified` defaults to `False`).
   - Example: *"Witness A says Daniel entered the building at 9:00 PM"* is stored as an `EvidenceClaim` attributed to `"Witness A"`, not as an established fact.
   - Conflicting claims from different sources are allowed to coexist.
3. **Entities (`Entity`)**
   - Canonical representations of people, locations, organizations, or objects (`entity_id`, `entity_type`, `canonical_name`, `aliases`).
   - Claims and events reference entities by `entity_id` to support alias resolution without mutating original quotes.
4. **Inferred / Reconstructed Events (`TimelineEvent`)**
   - Events the investigation believes may have occurred, linked to `supporting_claim_ids` and `related_entity_ids`.
   - Carries an explicit `verification_status` (`unverified`, `corroborated`, `disputed`, `verified`) and optional `confidence` (`0.0`–`1.0`).
   - A single `TimelineEvent` may be supported by multiple `EvidenceClaim` records.
5. **Investigation Output (`InvestigationReport`)**
   - Structured final output containing:
     - `findings`: each categorized via `FindingCategory` (`verified_fact`, `attributed_claim`, `assumption`, `speculation`) with `supporting_document_ids` and `supporting_claim_ids`.
     - `suspects`: `SuspectAssessment` records covering motive, opportunity, alibi, and alibi status.
     - `contradictions`: `Contradiction` records linking at least two conflicting `claim_ids`.
     - `unresolved_questions` and `confidence_explanation` to surface uncertainty explicitly.

## Key Modeling Decisions

- **Timezone-Aware Timestamps:** All `datetime` fields (`created_at`, `timestamp`, `time_range_end`, `generated_at`) require timezone-aware values (e.g., UTC). Naive datetimes are rejected to keep deterministic timestamp comparisons reliable.
- **Time Range Validation:** When both `timestamp` and `time_range_end` are provided, `time_range_end >= timestamp` is enforced; `time_range_end` cannot be set without `timestamp`.
- **Confidence vs. Truth:** `confidence` is bounded to `[0.0, 1.0]` and is modeled separately from `is_verified` / `verification_status` so high extraction confidence is never confused with factual truth.
- **No Silent Invention:** Optional fields (`timestamp`, `confidence`, `motive`, `alibi`, etc.) default to `None` rather than fabricated values.

# Detective AI — Investigation Engine

Phase 4 (`detective.engine`) performs deterministic investigative analysis over persisted `EvidenceDocument`, `Entity`, `EvidenceClaim`, and `TimelineEvent` records.

## Components

- **`TimelineReconstructor` (`timeline.py`):** Sorts dated events chronologically, preserves undated/approximate events separately without fabricating timestamps, detects overlapping time windows, and maps events to supporting `document_id`s.
- **`ContradictionDetector` (`contradictions.py`):** Compares pairs of claims referencing the same `PERSON` at overlapping timestamps, distinguishing confirmed logical incompatibilities (`severity="high"`) from potential location inconsistencies (`severity="medium"`).
- **`EvidenceGraph` (`relationships.py`):** In-memory graph connecting entities, claims, events, and source documents (`neighbors()`, `claims_for()`, `events_for()`, `trace_to_documents()`).
- **`SuspectEvaluator` (`suspects.py`):** Evaluates `PERSON` entities across motive, opportunity, and alibi claims without assigning arbitrary guilt scores (`likelihood=None`).
- **`InvestigationEngine` (`investigator.py`):** Orchestrates all subsystems and outputs an `InvestigationReport` with `FindingCategory` (`verified_fact` vs. `attributed_claim`), `contradictions`, `suspects`, `unresolved_questions`, and `confidence_explanation`.

## Known Limitations

- Contradiction detection and suspect cue matching are currently rule-based; nuanced semantic conflicts will be augmented by LLM reasoning in later phases.

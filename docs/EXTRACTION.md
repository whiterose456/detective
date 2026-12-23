# Detective AI — Entity, Claim & Event Extraction

Phase 3 transforms raw `EvidenceDocument` records into structured `Entity`, `EvidenceClaim`, and `TimelineEvent` records while preserving full provenance.

## Architecture (`detective.extraction`)

- **Interfaces (`base.py`):** `EntityExtractor`, `ClaimExtractor`, `EventExtractor` abstract base classes and intermediate schemas (`ExtractedEntity`, `ExtractedClaim`, `ExtractedEvent`).
- **Entity Resolution (`resolution.py`):** `EntityResolver` normalizes names (`normalize_name`) and matches by exact alias or normalized name. Ambiguous matches (`>1` candidate) are never auto-merged; `merge_entities()` performs explicit merging while preserving all aliases.
- **Deterministic Extractors (`deterministic.py`):** `RuleBasedEntityExtractor`, `RuleBasedClaimExtractor`, and `RuleBasedEventExtractor` provide API-free extraction with exact `char_start`/`char_end` offsets, PDF `page_number` provenance, and no fabricated timestamps for approximate expressions.
- **Optional LLM Extractors (`llm.py`):** `LLMEntityExtractor`, `LLMClaimExtractor`, and `LLMEventExtractor` accept any `StructuredLLMClient` and validate outputs with Pydantic.
- **Pipeline (`pipeline.py`):** `ExtractionPipeline.process_document()` coordinates extraction, entity resolution, offset validation, and idempotent persistence via `EvidenceRepository`.

## Example Usage

```python
from detective.extraction import (
    ExtractionPipeline,
    RuleBasedClaimExtractor,
    RuleBasedEntityExtractor,
    RuleBasedEventExtractor,
)
from detective.ingestion import ingest_file
from detective.models import DocumentType
from detective.storage import Database, EvidenceRepository

db = Database("detective.db")
db.initialize()
repo = EvidenceRepository(db)
repo.create_case("case-001", "The Missing Laptop")

doc = ingest_file("witness_a.txt", case_id="case-001", document_type=DocumentType.INTERVIEW)
repo.add_document(doc, on_duplicate="skip")

pipeline = ExtractionPipeline(
    entity_extractor=RuleBasedEntityExtractor(),
    claim_extractor=RuleBasedClaimExtractor(),
    event_extractor=RuleBasedEventExtractor(),
    repository=repo,
)
result = pipeline.process_document(doc)
```

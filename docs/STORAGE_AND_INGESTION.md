# Detective AI — Document Ingestion & SQLite Evidence Store

This document covers Phase 2: ingesting raw evidence files (`.txt`, `.json`, `.pdf`) and persisting them in a relational SQLite store with full provenance and referential integrity.

## Ingestion Workflow (`detective.ingestion`)

`ingest_file(path, case_id, document_type, ...)` performs:
1. **Format & Empty-File Validation:** Rejects missing files, unsupported extensions, empty `.txt` files, malformed or empty `.json` files, and `.pdf` files with 0 pages or no extractable text (`IngestionError`).
2. **Page-Level PDF Provenance:** Uses `pymupdf` to extract text per page and records `page_count` and `pages` (`page`, `char_start`, `char_end`) in `source_metadata`.
3. **Stable Document IDs:** `generate_document_id(case_id, name, content)` computes a deterministic SHA-256-based ID (`doc-<16-hex>`).

## SQLite Schema (`detective.storage.Database`)

Foreign keys are enabled on every connection (`PRAGMA foreign_keys = ON;`):

- `cases` (`case_id` PK, `title`, `description`, `created_at`)
- `evidence_documents` (`document_id` PK, `case_id` FK -> `cases`, `name`, `document_type`, `content`, `source_metadata`, `created_at`)
- `entities` (`entity_id` PK, `case_id` FK -> `cases`, `entity_type`, `canonical_name`, `aliases`, `description`)
- `evidence_claims` (`claim_id` PK, `case_id` FK -> `cases`, `document_id` FK -> `evidence_documents`, `statement`, `speaker_or_source`, `referenced_entity_ids`, `timestamp`, `time_range_end`, `confidence`, `is_verified`, `page_number`, `char_start`, `char_end`)

Indexes: `idx_documents_case_id`, `idx_entities_case_id`, `idx_claims_case_id`, `idx_claims_document_id`.

## Repository Usage Example

```python
from detective.ingestion import ingest_file
from detective.models import DocumentType
from detective.storage import Database, EvidenceRepository

db = Database("detective.db")
db.initialize()
repo = EvidenceRepository(db)

repo.create_case("case-001", "The Missing Laptop")
doc = ingest_file("witness_a.txt", case_id="case-001", document_type=DocumentType.INTERVIEW)
repo.add_document(doc, on_duplicate="skip")
```

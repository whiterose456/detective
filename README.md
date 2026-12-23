# Detective AI

**An evidence-driven AI investigation system that separates raw evidence, attributed witness claims, deterministic timeline/contradiction analysis, and LLM-assisted reasoning.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![PyMuPDF](https://img.shields.io/badge/PDF-PyMuPDF-blue)](https://pymupdf.readthedocs.io/)
[![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/pytest-37%20passing-brightgreen?logo=pytest&logoColor=white)](tests/)

![Detective AI Application Overview](docs/screenshots/application-overview.png)

---

## Why Detective AI?

Most AI document assistants act like generic RAG chatbots: they retrieve a chunk of text and guess an answer, often treating unverified witness statements as established facts.

**Detective AI** is engineered around a strict epistemic principle:

> **A witness statement is not automatically an established fact.**

If Witness A claims *"Daniel entered the building at 9:00 PM"*, the system preserves that statement as an attributed `EvidenceClaim` (`is_verified=False`) linked to its source document, speaker, and character/page offsets—never silently promoting it to truth.

---

## Key Capabilities

- **Multi-Format Evidence Ingestion (`detective.ingestion`):** Ingests `.txt`, `.json`, and `.pdf` (via `pymupdf` with page-level `char_start`/`char_end` provenance) and rejects empty or malformed files.
- **Relational Evidence Store (`detective.storage`):** SQLite persistence (`cases`, `evidence_documents`, `entities`, `evidence_claims`) with `PRAGMA foreign_keys = ON`, transaction rollback, and cross-case validation.
- **Structured Extraction & Safe Entity Resolution (`detective.extraction`):** Modular `EntityExtractor`, `ClaimExtractor`, and `EventExtractor` interfaces with deterministic rule-based extractors, optional `StructuredLLMClient` adapters, and `EntityResolver` (never auto-merges ambiguous entities).
- **Deterministic Investigation Engine (`detective.engine`):**
  - `TimelineReconstructor`: Chronological sorting that preserves undated/approximate events without fabricating timestamps.
  - `ContradictionDetector`: Detects incompatible actions (`high` severity) and conflicting locations at overlapping timestamps (`medium` severity).
  - `EvidenceGraph`: In-memory relationship graph tracing entities, claims, events, and source documents.
  - `SuspectEvaluator`: Evidence-based motive, opportunity, and alibi assessment without arbitrary guilt scores.
- **Tool-Calling AI Investigator (`detective.investigator`):** `AIInvestigator` orchestrates a bounded tool-calling loop over 9 read-only, case-isolated tools (`InvestigationToolRegistry`), rejects fabricated `cited_document_ids`, and supports `introduce_evidence()` for dynamic reassessment.
- **Automated Evaluation (`detective.evaluation`):** `CaseEvaluator` benchmarks the full pipeline against three mystery cases (`mansion-murder`, `missing-alibi`, `silent-witness`) with separate ground-truth `answer_key.json` files.

---

## System Architecture

```mermaid
flowchart LR
    A["Raw Evidence (.txt, .json, .pdf)"] --> B["Ingestion (PyMuPDF + SHA-256 IDs)"]
    B --> C[("SQLite Evidence Store")]
    C --> D["ExtractionPipeline (Rule-Based / LLM)"]
    D --> E["EntityResolver (Safe Alias Matching)"]
    E --> C
    C --> F["InvestigationEngine (Timeline, Contradictions, Graph, Suspects)"]
    F --> G["InvestigationReport (Pydantic)"]
    C --> H["InvestigationToolRegistry (9 Case-Isolated Tools)"]
    H --> I["AIInvestigator (OpenAI / Mock LLM)"]
    I --> J["InvestigatorAnswer (Verified Citations)"]
    C --> K["Streamlit UI (app/streamlit_app.py)"]
```

---

## Application Screenshots

### Evidence Explorer
![Evidence Explorer](docs/screenshots/evidence-explorer.png)
*The **Documents & Upload** tab displaying the ingested `evidence.txt` document in the Document Inventory with its preserved raw text.*

### Investigation Results
![Investigation Results](docs/screenshots/investigation-results.png)
*The **Entities, Contradictions & Suspects** tab showing extracted entities, detected contradictions across overlapping claims, and suspect assessments.*

### Final Investigation Report
![Final Investigation Report](docs/screenshots/final-report.png)
*The **Investigation Report** tab presenting the case summary, confidence explanation, and structured `InvestigationReport` JSON output.*

---

## Project Structure

```text
detective/
├── app/
│   └── streamlit_app.py          # Modular Streamlit investigator UI
├── cases/
│   ├── mansion_murder/           # Easy case + answer_key.json
│   ├── missing_alibi/            # Medium case + answer_key.json
│   └── silent_witness/           # Hard case + new_evidence.txt + answer_key.json
├── docs/
│   ├── DATA_MODEL.md             # Epistemic hierarchy & Pydantic schemas
│   ├── STORAGE_AND_INGESTION.md  # SQLite schema & ingestion workflow
│   ├── EXTRACTION.md             # Extraction & entity resolution design
│   ├── INVESTIGATION_ENGINE.md   # Deterministic analysis subsystems
│   ├── AI_INVESTIGATOR.md        # Tool registry & orchestration
│   ├── EVALUATION.md             # Evaluation methodology
│   └── screenshots/              # Genuine Streamlit UI captures
├── src/detective/
│   ├── models/                   # Core Pydantic domain models
│   ├── ingestion/                # .txt, .json, .pdf loaders
│   ├── storage/                  # SQLite Database & EvidenceRepository
│   ├── extraction/               # Extractors, EntityResolver, ExtractionPipeline
│   ├── engine/                   # Timeline, Contradictions, Graph, Suspects, Engine
│   ├── investigator/             # AIInvestigator, ToolRegistry, OpenAI & Mock LLMs
│   └── evaluation/               # CaseEvaluator & EvaluationSuiteResult
└── tests/                        # 37 API-free Pytest tests
```

---

## Installation & Quick Start

```bash
# 1. Clone and install in editable mode with dev dependencies
git clone https://github.com/whiterose456/detective.git
cd detective
pip install -e ".[dev]"

# 2. Optional: install Streamlit UI dependencies
pip install -e ".[ui]"

# 3. Run the full test suite (37 tests, no API key required)
pytest -v

# 4. Launch the Streamlit investigator interface
streamlit run app/streamlit_app.py
```

### Environment Configuration (Optional Live LLM)

All deterministic pipelines and tests run without an API key. To use `OpenAIInvestigatorLLM`, copy `.env.example` to `.env` and configure:

```env
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

---

## Evaluation & Testing

`CaseEvaluator` runs end-to-end ingestion, extraction, contradiction detection, and reassessment against three mystery cases:

| Case | Difficulty | Focus |
| :--- | :--- | :--- |
| `mansion-murder` | Easy | Straightforward timeline & security log corroboration |
| `missing-alibi` | Medium | Conflicting witness alibis at overlapping timestamps |
| `silent-witness` | Hard | Overlapping timelines, approximate times, and `new_evidence.txt` reassessment |

Run `pytest -v` to execute all **37** unit, integration, and evaluation tests.

---

## Known Limitations

- **Streamlit UI Scope:** `app/streamlit_app.py` currently supports case management, document upload/inventory, entities, contradictions, suspect assessments, and the investigation report; interactive follow-up Q&A (`AIInvestigator.ask()`) is implemented in Python but not yet wired into a Streamlit chat tab.
- **Rule-Based Extraction & Contradictions:** The default `RuleBasedEntityExtractor` and `ContradictionDetector` rely on proper-noun and location/negation patterns; nuanced semantic conflicts require an LLM-backed extractor.
- **Orchestration & Retrieval:** Retrieval uses SQLite + keyword search (`search_evidence`), and orchestration uses a bounded Python tool-calling loop rather than LangGraph or BM25.

# Detective AI

An internship project exploring a document-based investigation workflow. The system ingests case evidence, extracts structured information, performs timeline and contradiction analysis, and provides an optional LLM-assisted investigation interface.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![PyMuPDF](https://img.shields.io/badge/PDF-PyMuPDF-blue)](https://pymupdf.readthedocs.io/)
[![SQLite](https://img.shields.io/badge/Storage-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/pytest-37%20passing-brightgreen?logo=pytest&logoColor=white)](tests/)

![Detective AI Application Overview](docs/screenshots/application-overview.png)

---

## Project Overview

The project explores how a document-based investigation system can organize multiple sources of case evidence and help an investigator examine entities, events, timelines, and conflicting statements.

A key design decision is to distinguish information reported by a source from information that has been independently verified. For example, if a witness states that "Daniel entered the building at 9:00 PM", the system stores this as an attributed `EvidenceClaim` linked to its source document, speaker, and character/page offsets. The claim is not automatically treated as an established fact.

The implementation combines deterministic processing with an optional LLM-backed investigator. The deterministic components handle evidence storage and analysis; the LLM component can query case-isolated tools and return answers with document references.

---

## Implemented Components

- **Evidence ingestion (`detective.ingestion`):** Loads `.txt`, `.json`, and `.pdf` files. PDF text is extracted with PyMuPDF, retaining page-level character offsets. Empty and malformed inputs are rejected.
- **Evidence storage (`detective.storage`):** Stores cases, evidence documents, entities, and claims in SQLite. The repository enables foreign-key checks and uses transactions for write operations.
- **Structured extraction (`detective.extraction`):** Provides entity, claim, and event extraction interfaces, deterministic rule-based implementations, optional structured-LLM adapters, and entity resolution. Ambiguous entity matches are not merged automatically.
- **Investigation analysis (`detective.engine`):**
  - `TimelineReconstructor` sorts events chronologically while retaining undated or approximate events.
  - `ContradictionDetector` checks for incompatible actions and conflicting locations at overlapping timestamps.
  - `EvidenceGraph` represents relationships between entities, claims, events, and source documents.
  - `SuspectEvaluator` organizes evidence relevant to motive, opportunity, and alibi. It does not assign an arbitrary numerical guilt score.
- **LLM-assisted investigation (`detective.investigator`):** `AIInvestigator` runs a bounded tool-calling loop over nine read-only, case-isolated investigation tools. The implementation validates cited document IDs and includes `introduce_evidence()` for reassessment after new evidence is added.
- **Evaluation (`detective.evaluation`):** `CaseEvaluator` runs the pipeline against three fictional cases, each with a separate `answer_key.json`.

---

## System Architecture

The diagram shows the main data flow between the implemented components.

```mermaid
flowchart LR
    A["Raw Evidence (.txt, .json, .pdf)"] --> B["Ingestion (PyMuPDF + SHA-256 IDs)"]
    B --> C[("SQLite Evidence Store")]
    C --> D["ExtractionPipeline (Rule-Based / LLM)"]
    D --> E["EntityResolver"]
    E --> C
    C --> F["InvestigationEngine (Timeline, Contradictions, Graph, Suspects)"]
    F --> G["InvestigationReport (Pydantic)"]
    C --> H["InvestigationToolRegistry (9 Case-Isolated Tools)"]
    H --> I["AIInvestigator (OpenAI / Mock LLM)"]
    I --> J["InvestigatorAnswer"]
    C --> K["Streamlit UI (app/streamlit_app.py)"]
```

---

## Application Screenshots

### Evidence Explorer

![Evidence Explorer](docs/screenshots/evidence-explorer.png)

*The Documents & Upload tab showing an ingested document in the document inventory.*

### Investigation Results

![Investigation Results](docs/screenshots/investigation-results.png)

*The entities, contradictions, and suspects view showing extracted entities, detected conflicts, and suspect assessments.*

### Investigation Report

![Investigation Report](docs/screenshots/final-report.png)

*The report view showing the case summary, confidence explanation, and structured report output.*

---

## Project Structure

```text
detective/
├── app/
│   └── streamlit_app.py          # Streamlit investigation interface
├── cases/
│   ├── mansion_murder/           # Easy case + answer_key.json
│   ├── missing_alibi/            # Medium case + answer_key.json
│   └── silent_witness/           # Hard case + new_evidence.txt + answer_key.json
├── docs/
│   ├── DATA_MODEL.md             # Data model and Pydantic schemas
│   ├── STORAGE_AND_INGESTION.md  # SQLite schema and ingestion workflow
│   ├── EXTRACTION.md             # Extraction and entity resolution
│   ├── INVESTIGATION_ENGINE.md   # Deterministic analysis components
│   ├── AI_INVESTIGATOR.md        # Tool registry and orchestration
│   ├── EVALUATION.md             # Evaluation methodology
│   └── screenshots/              # Streamlit application screenshots
├── src/detective/
│   ├── models/                   # Core Pydantic domain models
│   ├── ingestion/                # .txt, .json, and .pdf loaders
│   ├── storage/                  # SQLite database and repository
│   ├── extraction/               # Extractors and entity resolution
│   ├── engine/                   # Timeline, contradictions, graph, suspects
│   ├── investigator/             # Investigator, tools, and LLM adapters
│   └── evaluation/               # Case evaluator and evaluation results
└── tests/                        # Pytest test suite
```

---

## Installation and Quick Start

```bash
# Clone the repository
git clone https://github.com/whiterose456/detective.git
cd detective

# Install the package with development dependencies
pip install -e ".[dev]"

# Optional: install dependencies for the Streamlit interface
pip install -e ".[ui]"

# Run the test suite
pytest -v

# Start the application
streamlit run app/streamlit_app.py
```

### Optional LLM Configuration

The deterministic pipeline and test suite can run without an API key. To use `OpenAIInvestigatorLLM`, copy `.env.example` to `.env` and set the relevant values:

```env
OPENAI_API_KEY=your-api-key-here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

---

## Evaluation and Testing

The evaluation suite runs the ingestion, extraction, contradiction analysis, and reassessment workflow against three fictional cases.

| Case | Difficulty | Evaluation focus |
| :--- | :--- | :--- |
| `mansion-murder` | Easy | Timeline construction and security-log corroboration |
| `missing-alibi` | Medium | Conflicting witness alibis at overlapping timestamps |
| `silent-witness` | Hard | Overlapping timelines, approximate times, and reassessment with `new_evidence.txt` |

Run the automated tests with:

```bash
pytest -v
```

The current README records 37 passing tests. Re-run the suite in the environment used for review to confirm the result.

---

## Known Limitations

- **Streamlit interface:** The current interface supports case management, document upload and inventory, entity views, contradiction results, suspect assessments, and investigation reports. Follow-up Q&A through `AIInvestigator.ask()` is available in Python but is not yet connected to a Streamlit chat interface.
- **Rule-based extraction and contradiction detection:** The default implementations use pattern-based rules. They may miss nuanced references or semantic conflicts that require broader context.
- **Retrieval and orchestration:** Evidence lookup currently uses SQLite keyword search. The investigator uses a bounded Python tool-calling loop; LangGraph and BM25 are not part of the current implementation.
- **LLM dependence:** LLM-assisted extraction and investigation depend on a compatible API configuration. The deterministic components can be exercised without a live model.

---

## Project Status

This repository contains the implementation and evaluation materials for an internship project. The three included cases provide different investigation scenarios for testing the pipeline. The limitations above describe areas that are not yet integrated or that may need further work.

# Detective AI

An evidence-driven AI investigation system for analyzing fictional mysteries across scattered, multi-format case documents.

> [!NOTE]
> **Development Status: Early Stage (Foundation)**
> This repository is currently in its initial foundation phase. No investigation engine, retrieval pipeline, evaluation suite, or case files have been implemented yet. All system capabilities, architecture, and evaluation plans described below are **planned**.

---

## Project Vision

Detective AI is an AI engineering project focused on **agent orchestration, structured extraction, retrieval, evidence-grounded reasoning, and systematic evaluation**.

Rather than acting as a generic RAG chatbot that guesses who committed a fictional crime, the system is designed to investigate a case file methodically—connecting clues across documents, reconstructing timelines, surfacing contradictions, and producing an auditable, defensible investigation report.

### Crucial Design Principle

**A witness statement is not automatically an established fact.**

For example, if a witness claims that *Daniel entered a building at 9:00 PM*, the system must preserve that claim as a statement attributed to that witness, rather than treating it as independently verified truth. Distinguishing between verified facts, attributed claims, assumptions, and speculation is central to the system's reasoning model.

---

## Core Objectives (Planned)

The eventual system is designed to:

1. **Ingest and analyze** multiple evidence documents (witness interviews, chat logs, emails, CCTV summaries, incident reports, timelines, and other clues).
2. **Extract structured entities** including people, locations, events, relationships, and timestamps.
3. **Reconstruct an event timeline** from disparate sources.
4. **Identify contradictions** between witness statements and other evidence.
5. **Connect clues** across different documents.
6. **Analyze suspects** across motives, opportunities, and alibis.
7. **Answer follow-up investigator questions** grounded in the case file.
8. **Cite original evidence** (document IDs and source references) supporting every conclusion.
9. **Distinguish** verified facts, attributed statements, assumptions, and speculation.
10. **Explain confidence levels and uncertainty** explicitly.
11. **Produce a final investigation report** identifying the most likely suspect(s) and supporting rationale.
12. **Reassess conclusions** dynamically when new evidence is introduced.

---

## Intended Architecture & Engineering Principles

The system follows a clean, auditable, and pragmatic architecture:

- **Separate Preparation from Investigation:** Document parsing, chunking, and initial indexing are separated from investigation-time reasoning.
- **Deterministic Python Where Precision Matters:** Timestamp comparisons, schema validation, and source attribution are handled deterministically in Python.
- **LLMs for Semantic Reasoning:** LLMs are used for semantic extraction, entity/relationship interpretation, and ambiguous reasoning—not arithmetic or date math.
- **Full Provenance:** Original evidence, document identifiers, and source references are preserved throughout the pipeline.
- **Minimal Infrastructure:** Avoid unnecessary external infrastructure (such as PostgreSQL or Qdrant) unless a clear need is demonstrated.

---

## Technology Direction (Planned)

| Component | Intended Technology |
| :--- | :--- |
| **Language** | Python |
| **Data Validation & Schemas** | Pydantic |
| **PDF Processing** | PyMuPDF |
| **Initial Retrieval** | BM25 (with optional embeddings/vector retrieval when justified) |
| **Evidence Storage** | JSON / SQLite |
| **Agent Orchestration** | LangGraph (for stateful investigation workflows) |
| **LLM Integration** | OpenAI-compatible LLM API |
| **Interface** | Streamlit (potential investigator UI) |
| **Testing & Evaluation** | Pytest |

---

## Evaluation Strategy (Planned)

To measure reasoning quality, retrieval accuracy, and citation fidelity, the project will include at least three fictional mystery evaluation cases, each paired with a predefined answer key:

- **Easy:** A missing laptop, four suspects, and relatively straightforward evidence.
- **Intermediate:** Misleading alibis, unreliable witnesses, and conflicting statements.
- **Advanced:** Overlapping timelines, hidden relationships, interconnected clues, and misleading leads.

Evaluation will test whether the system reaches the correct conclusion **and** supports it with the correct, accurately cited evidence.

---

## Development Roadmap

### Implemented
- [x] Repository initialization and project foundation (`README.md`)

### Planned
- [ ] **Phase 1 — Project Setup & Schemas:** Python package structure, `pyproject.toml`, Pydantic models for evidence, claims, entities, timelines, and reports.
- [ ] **Phase 2 — Document Ingestion & Storage:** PyMuPDF / text ingestion, deterministic source attribution, and JSON/SQLite evidence store.
- [ ] **Phase 3 — Retrieval & Extraction:** BM25 retrieval, structured entity/event extraction, and claim-vs-fact separation.
- [ ] **Phase 4 — Investigation Agent:** Stateful LangGraph orchestration, timeline reconstruction, contradiction detection, and report generation.
- [ ] **Phase 5 — Evaluation Suite:** Easy, Intermediate, and Advanced mystery cases with answer keys and Pytest evaluation harnesses.
- [ ] **Phase 6 — Interface:** Streamlit UI for interactive investigation and follow-up questioning.

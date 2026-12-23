# Detective AI — AI Investigator & Tool Orchestration

Phase 5 (`detective.investigator`) adds a provider-independent, tool-calling AI investigator on top of the deterministic investigation engine.

## Components

- **LLM Abstraction (`llm.py`):** `InvestigatorLLM` protocol, `LLMResponse`, `ToolCall`, `InvestigatorAnswer`, `LLMError`, and `MockInvestigatorLLM` for API-free testing.
- **Controlled Tool Registry (`tools.py`):** `InvestigationToolRegistry` exposes 9 read-only, case-isolated tools (`search_evidence`, `get_document`, `get_entity`, `get_entity_timeline`, `get_case_timeline`, `find_contradictions`, `explore_relationships`, `get_suspect_assessments`, `generate_report`) with Pydantic argument validation.
- **Orchestrator & Reassessment (`agent.py`):**
  - `AIInvestigator.ask(question)` runs a bounded tool-calling loop (`max_iterations`), preserves `InvestigationState` (`history`, `tool_results`, `previous_reports`), and rejects fabricated `cited_document_ids`.
  - `AIInvestigator.introduce_evidence(document, pipeline)` runs targeted extraction on new evidence, preserves the previous `InvestigationReport`, and generates an updated report.

## Known Limitations

- Requires an OpenAI-compatible `InvestigatorLLM` adapter to connect to a live LLM endpoint; `MockInvestigatorLLM` is provided for deterministic testing.

# Detective AI — Evaluation, Case Studies & Interface

Phase 6 adds reproducible mystery case studies, an automated evaluation framework, a production OpenAI-compatible LLM adapter, and a Streamlit investigator interface.

## Case Studies (`cases/`)

1. **`mansion_murder/` (Easy):** Straightforward timeline with corroborating security log.
2. **`missing_alibi/` (Medium):** Conflicting witness alibis at overlapping timestamps.
3. **`silent_witness/` (Hard):** Overlapping timelines, approximate time expressions, and `new_evidence.txt` for dynamic reassessment.

Each case stores its ground-truth `answer_key.json` separately from the evidence documents.

## Evaluation Framework (`detective.evaluation`)

`CaseEvaluator.evaluate_all(cases_dir, work_dir)` runs the full pipeline (ingestion -> SQLite -> extraction -> investigation engine -> reassessment) and outputs:
- Machine-readable JSON (`EvaluationSuiteResult.model_dump_json()`)
- Human-readable Markdown (`EvaluationSuiteResult.to_markdown()`)

## Production LLM Adapter (`detective.investigator.openai_adapter`)

`OpenAIInvestigatorLLM` reads `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` from environment variables and supports tool calling and structured error handling (`LLMError`).

## Streamlit Interface (`app/streamlit_app.py`)

Install optional UI dependencies and run:
```bash
pip install -e ".[ui]"
streamlit run app/streamlit_app.py
```

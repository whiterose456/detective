"""AIInvestigator orchestrator, conversation state, and dynamic reassessment."""

import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from detective.engine import InvestigationEngine
from detective.extraction import ExtractionPipeline
from detective.investigator.llm import InvestigatorAnswer, InvestigatorLLM, LLMError
from detective.investigator.tools import InvestigationToolRegistry, ToolError
from detective.models.events import TimelineEvent
from detective.models.evidence import EvidenceDocument
from detective.models.investigation import InvestigationReport
from detective.storage.repository import EvidenceRepository


class InvestigationState(BaseModel):
    """Tracks conversation history, tool results, and historical reports for one case."""

    case_id: str = Field(..., min_length=1)
    history: list[dict[str, Any]] = Field(default_factory=list)
    tool_results: list[dict[str, Any]] = Field(default_factory=list)
    previous_reports: list[InvestigationReport] = Field(default_factory=list)


class ReassessmentResult(BaseModel):
    """Summary of what changed when new evidence was introduced."""

    new_document_id: str
    extracted_entities_count: int
    extracted_claims_count: int
    previous_report: InvestigationReport | None
    updated_report: InvestigationReport


class AIInvestigator:
    """Tool-calling AI investigator grounded in case evidence."""

    def __init__(
        self,
        *,
        case_id: str,
        llm: InvestigatorLLM,
        repository: EvidenceRepository,
        events: list[TimelineEvent] | None = None,
        max_iterations: int = 5,
    ) -> None:
        self.case_id = case_id
        self.llm = llm
        self.repository = repository
        self.registry = InvestigationToolRegistry(case_id, repository, events)
        self.max_iterations = max_iterations
        self.state = InvestigationState(case_id=case_id)

    def ask(self, question: str) -> InvestigatorAnswer:
        """Answer an investigator question using controlled tools and evidence grounding."""
        self.state.history.append({"role": "user", "content": question})
        valid_doc_ids = {
            d.document_id for d in self.repository.list_documents_by_case(self.case_id)
        }

        for _ in range(self.max_iterations):
            response = self.llm.generate(self.state.history, self.registry.tool_specs())

            if response.tool_calls:
                for tc in response.tool_calls:
                    try:
                        result = self.registry.execute(tc.tool_name, tc.arguments)
                        payload: dict[str, Any] = {"ok": True, "result": result}
                    except ToolError as exc:
                        payload = {"ok": False, "error": str(exc)}

                    self.state.tool_results.append(
                        {"call_id": tc.call_id, "tool_name": tc.tool_name, **payload}
                    )
                    self.state.history.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.call_id,
                            "name": tc.tool_name,
                            "content": json.dumps(payload),
                        }
                    )
                continue

            if response.content is None:
                raise LLMError("LLM returned neither tool_calls nor content.")

            try:
                raw = json.loads(response.content)
                answer = InvestigatorAnswer.model_validate(raw)
            except (json.JSONDecodeError, ValidationError) as exc:
                raise LLMError(f"Malformed investigator answer: {exc}") from exc

            # Reject/strip any fabricated document citations not in this case
            invalid_citations = [
                did for did in answer.cited_document_ids if did not in valid_doc_ids
            ]
            if invalid_citations:
                raise LLMError(
                    f"LLM cited non-existent or out-of-case document(s): {invalid_citations}"
                )

            self.state.history.append({"role": "assistant", "content": response.content})
            return answer

        raise LLMError(
            f"Orchestration exceeded max_iterations ({self.max_iterations}) without a final answer."
        )

    def introduce_evidence(
        self,
        document: EvidenceDocument,
        pipeline: ExtractionPipeline,
    ) -> ReassessmentResult:
        """Ingest new evidence, run targeted extraction, and reassess the case."""
        if document.case_id != self.case_id:
            raise ToolError(
                f"Cannot introduce document '{document.document_id}' from case '{document.case_id}' "
                f"into case '{self.case_id}'."
            )

        engine = InvestigationEngine(self.repository)
        prev_report = (
            self.state.previous_reports[-1]
            if self.state.previous_reports
            else engine.investigate(self.case_id, self.registry.events)
        )
        if not self.state.previous_reports:
            self.state.previous_reports.append(prev_report)

        self.repository.add_document(document, on_duplicate="skip")
        extraction = pipeline.process_document(document)
        self.registry.events.extend(extraction.events)

        updated_report = engine.investigate(self.case_id, self.registry.events)
        self.state.previous_reports.append(updated_report)

        return ReassessmentResult(
            new_document_id=document.document_id,
            extracted_entities_count=len(extraction.entities),
            extracted_claims_count=len(extraction.claims),
            previous_report=prev_report,
            updated_report=updated_report,
        )

"""Controlled, case-isolated investigation tool registry."""

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from detective.engine import (
    ContradictionDetector,
    EvidenceGraph,
    InvestigationEngine,
    SuspectEvaluator,
    TimelineReconstructor,
)
from detective.models.events import TimelineEvent
from detective.storage.repository import EvidenceRepository


class ToolError(Exception):
    """Raised when a tool is unknown, receives invalid arguments, or fails."""


class _SearchInput(BaseModel):
    query: str = Field(..., min_length=1)


class _DocumentInput(BaseModel):
    document_id: str = Field(..., min_length=1)


class _EntityInput(BaseModel):
    entity_id: str = Field(..., min_length=1)


class _EmptyInput(BaseModel):
    pass


class InvestigationToolRegistry:
    """Exposes read-only, case-isolated investigative tools to the AI Investigator."""

    def __init__(
        self,
        case_id: str,
        repository: EvidenceRepository,
        events: list[TimelineEvent] | None = None,
    ) -> None:
        self.case_id = case_id
        self.repository = repository
        self.events = [e for e in (events or []) if e.case_id == case_id]
        self._schemas: dict[str, tuple[type[BaseModel], str]] = {
            "search_evidence": (_SearchInput, "Search case documents and claims by keyword."),
            "get_document": (_DocumentInput, "Retrieve a case document by document_id."),
            "get_entity": (_EntityInput, "Retrieve an entity by entity_id."),
            "get_entity_timeline": (_EntityInput, "Retrieve timeline events for an entity."),
            "get_case_timeline": (_EmptyInput, "Retrieve the reconstructed case timeline."),
            "find_contradictions": (_EmptyInput, "Detect contradictions across case claims."),
            "explore_relationships": (_EntityInput, "Explore connected entities and documents."),
            "get_suspect_assessments": (_EmptyInput, "Evaluate suspects in the case."),
            "generate_report": (_EmptyInput, "Generate a full InvestigationReport."),
        }

    def tool_specs(self) -> list[dict[str, Any]]:
        """Return JSON-schema descriptions of all available tools."""
        return [
            {
                "name": name,
                "description": desc,
                "parameters": schema.model_json_schema(),
            }
            for name, (schema, desc) in self._schemas.items()
        ]

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Validate arguments and execute a controlled tool within self.case_id."""
        if tool_name not in self._schemas:
            raise ToolError(f"Unknown tool: '{tool_name}'")

        schema, _ = self._schemas[tool_name]
        try:
            parsed = schema.model_validate(arguments)
        except ValidationError as exc:
            raise ToolError(f"Invalid arguments for '{tool_name}': {exc}") from exc

        if tool_name == "search_evidence":
            assert isinstance(parsed, _SearchInput)
            q = parsed.query.lower()
            docs = self.repository.list_documents_by_case(self.case_id)
            doc_hits = [
                {"document_id": d.document_id, "name": d.name}
                for d in docs
                if q in d.content.lower() or q in d.name.lower()
            ]
            claims = [
                c
                for d in docs
                for c in self.repository.list_claims_by_document(d.document_id)
                if q in c.statement.lower() or q in c.speaker_or_source.lower()
            ]
            return {
                "documents": doc_hits,
                "claims": [c.model_dump(mode="json") for c in claims],
            }

        if tool_name == "get_document":
            assert isinstance(parsed, _DocumentInput)
            doc = self.repository.get_document(parsed.document_id)
            if doc is None or doc.case_id != self.case_id:
                raise ToolError(
                    f"Document '{parsed.document_id}' not found in case '{self.case_id}'."
                )
            return doc.model_dump(mode="json")

        if tool_name == "get_entity":
            assert isinstance(parsed, _EntityInput)
            ent = self.repository.get_entity(parsed.entity_id)
            if ent is None or ent.case_id != self.case_id:
                raise ToolError(
                    f"Entity '{parsed.entity_id}' not found in case '{self.case_id}'."
                )
            return ent.model_dump(mode="json")

        if tool_name == "get_entity_timeline":
            assert isinstance(parsed, _EntityInput)
            ent = self.repository.get_entity(parsed.entity_id)
            if ent is None or ent.case_id != self.case_id:
                raise ToolError(
                    f"Entity '{parsed.entity_id}' not found in case '{self.case_id}'."
                )
            matched = [e for e in self.events if parsed.entity_id in e.related_entity_ids]
            return {"events": [e.model_dump(mode="json") for e in matched]}

        if tool_name == "get_case_timeline":
            docs = self.repository.list_documents_by_case(self.case_id)
            claims = [
                c for d in docs for c in self.repository.list_claims_by_document(d.document_id)
            ]
            res = TimelineReconstructor().reconstruct(self.events, claims)
            return {
                "ordered_events": [e.model_dump(mode="json") for e in res.ordered_events],
                "undated_events": [e.model_dump(mode="json") for e in res.undated_events],
                "overlapping_pairs": res.overlapping_pairs,
            }

        if tool_name == "find_contradictions":
            docs = self.repository.list_documents_by_case(self.case_id)
            entities = self.repository.list_entities_by_case(self.case_id)
            claims = [
                c for d in docs for c in self.repository.list_claims_by_document(d.document_id)
            ]
            contras = ContradictionDetector().detect(claims, entities)
            return {"contradictions": [c.model_dump(mode="json") for c in contras]}

        if tool_name == "explore_relationships":
            assert isinstance(parsed, _EntityInput)
            ent = self.repository.get_entity(parsed.entity_id)
            if ent is None or ent.case_id != self.case_id:
                raise ToolError(
                    f"Entity '{parsed.entity_id}' not found in case '{self.case_id}'."
                )
            docs = self.repository.list_documents_by_case(self.case_id)
            entities = self.repository.list_entities_by_case(self.case_id)
            claims = [
                c for d in docs for c in self.repository.list_claims_by_document(d.document_id)
            ]
            graph = EvidenceGraph(entities, claims, self.events)
            return {
                "neighbors": [n.model_dump(mode="json") for n in graph.neighbors(parsed.entity_id)],
                "document_ids": graph.trace_to_documents(parsed.entity_id),
            }

        if tool_name == "get_suspect_assessments":
            docs = self.repository.list_documents_by_case(self.case_id)
            entities = self.repository.list_entities_by_case(self.case_id)
            claims = [
                c for d in docs for c in self.repository.list_claims_by_document(d.document_id)
            ]
            contras = ContradictionDetector().detect(claims, entities)
            suspects = SuspectEvaluator().evaluate(entities, claims, contras)
            return {"suspects": [s.model_dump(mode="json") for s in suspects]}

        # generate_report
        report = InvestigationEngine(self.repository).investigate(self.case_id, self.events)
        return report.model_dump(mode="json")

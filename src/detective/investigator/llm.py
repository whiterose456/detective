"""Provider-independent LLM abstraction for the AI Investigator."""

from typing import Any, Protocol

from pydantic import BaseModel, Field


class LLMError(Exception):
    """Raised on LLM API failures, timeouts, or malformed responses."""


class ToolCall(BaseModel):
    """A structured tool invocation requested by the LLM."""

    call_id: str = Field(..., min_length=1)
    tool_name: str = Field(..., min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    """Response from an InvestigatorLLM turn."""

    content: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


class InvestigatorAnswer(BaseModel):
    """Structured, evidence-grounded answer returned to the investigator."""

    answer: str = Field(..., min_length=1)
    verified_facts: list[str] = Field(default_factory=list)
    attributed_claims: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    speculation: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    cited_document_ids: list[str] = Field(default_factory=list)
    confidence_explanation: str = Field(..., min_length=1)
    abstained: bool = False


class InvestigatorLLM(Protocol):
    """Protocol for any OpenAI-compatible or mock LLM backend."""

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        """Produce either tool calls or a final JSON/text response."""
        ...


class MockInvestigatorLLM:
    """Deterministic mock LLM for API-free testing."""

    def __init__(self, responses: list[LLMResponse]) -> None:
        self._responses = list(responses)
        self.calls: list[list[dict[str, Any]]] = []

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        self.calls.append(list(messages))
        if not self._responses:
            raise LLMError("MockInvestigatorLLM ran out of scripted responses.")
        return self._responses.pop(0)

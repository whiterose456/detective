"""Optional LLM-backed extractors using a provider-agnostic structured output protocol."""

from typing import Any, Protocol

from pydantic import BaseModel, Field, ValidationError

from detective.extraction.base import (
    ClaimExtractor,
    EntityExtractor,
    EventExtractor,
    ExtractedClaim,
    ExtractedEntity,
    ExtractedEvent,
    ExtractionError,
)
from detective.models.evidence import EvidenceDocument


class StructuredLLMClient(Protocol):
    """Provider-independent interface for structured LLM extraction."""

    def extract_structured(
        self, *, system_prompt: str, user_prompt: str, response_model: type[BaseModel]
    ) -> BaseModel | dict[str, Any]:
        """Return a structured response matching response_model."""
        ...


class _EntityBatch(BaseModel):
    entities: list[ExtractedEntity] = Field(default_factory=list)


class _ClaimBatch(BaseModel):
    claims: list[ExtractedClaim] = Field(default_factory=list)


class _EventBatch(BaseModel):
    events: list[ExtractedEvent] = Field(default_factory=list)


class LLMEntityExtractor(EntityExtractor):
    """Extracts entities via a StructuredLLMClient with Pydantic validation."""

    def __init__(self, client: StructuredLLMClient) -> None:
        self.client = client

    def extract(self, document: EvidenceDocument) -> list[ExtractedEntity]:
        try:
            raw = self.client.extract_structured(
                system_prompt="Extract people, locations, organizations, and objects from the evidence.",
                user_prompt=document.content,
                response_model=_EntityBatch,
            )
            batch = raw if isinstance(raw, _EntityBatch) else _EntityBatch.model_validate(raw)
            return batch.entities
        except ValidationError as exc:
            raise ExtractionError(f"Invalid entity extraction output: {exc}") from exc


class LLMClaimExtractor(ClaimExtractor):
    """Extracts attributed claims via a StructuredLLMClient with Pydantic validation."""

    def __init__(self, client: StructuredLLMClient) -> None:
        self.client = client

    def extract(self, document: EvidenceDocument) -> list[ExtractedClaim]:
        try:
            raw = self.client.extract_structured(
                system_prompt="Extract exact attributed quotations and speaker/source from the evidence.",
                user_prompt=document.content,
                response_model=_ClaimBatch,
            )
            batch = raw if isinstance(raw, _ClaimBatch) else _ClaimBatch.model_validate(raw)
            return batch.claims
        except ValidationError as exc:
            raise ExtractionError(f"Invalid claim extraction output: {exc}") from exc


class LLMEventExtractor(EventExtractor):
    """Extracts timeline events via a StructuredLLMClient with Pydantic validation."""

    def __init__(self, client: StructuredLLMClient) -> None:
        self.client = client

    def extract(
        self, document: EvidenceDocument, claims: list[ExtractedClaim]
    ) -> list[ExtractedEvent]:
        try:
            claims_text = "\n".join(f"[{i}] {c.speaker_or_source}: {c.statement}" for i, c in enumerate(claims))
            raw = self.client.extract_structured(
                system_prompt="Extract timeline events supported by the provided claims.",
                user_prompt=f"Document:\n{document.content}\n\nClaims:\n{claims_text}",
                response_model=_EventBatch,
            )
            batch = raw if isinstance(raw, _EventBatch) else _EventBatch.model_validate(raw)
            return batch.events
        except ValidationError as exc:
            raise ExtractionError(f"Invalid event extraction output: {exc}") from exc

"""Structured entity, claim, and event extraction for Detective AI."""

from detective.extraction.base import (
    ClaimExtractor,
    EntityExtractor,
    EventExtractor,
    ExtractedClaim,
    ExtractedEntity,
    ExtractedEvent,
    ExtractionError,
)
from detective.extraction.deterministic import (
    RuleBasedClaimExtractor,
    RuleBasedEntityExtractor,
    RuleBasedEventExtractor,
)
from detective.extraction.llm import (
    LLMClaimExtractor,
    LLMEntityExtractor,
    LLMEventExtractor,
    StructuredLLMClient,
)
from detective.extraction.pipeline import ExtractionPipeline, ExtractionResult
from detective.extraction.resolution import EntityResolver, normalize_name

__all__ = [
    "ClaimExtractor",
    "EntityExtractor",
    "EntityResolver",
    "EventExtractor",
    "ExtractedClaim",
    "ExtractedEntity",
    "ExtractedEvent",
    "ExtractionError",
    "ExtractionPipeline",
    "ExtractionResult",
    "LLMClaimExtractor",
    "LLMEntityExtractor",
    "LLMEventExtractor",
    "RuleBasedClaimExtractor",
    "RuleBasedEntityExtractor",
    "RuleBasedEventExtractor",
    "StructuredLLMClient",
    "normalize_name",
]

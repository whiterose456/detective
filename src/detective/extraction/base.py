"""Base interfaces and structured extraction schemas for Detective AI."""

from abc import ABC, abstractmethod
from datetime import datetime

from pydantic import BaseModel, Field

from detective.models.entities import EntityType
from detective.models.evidence import EvidenceDocument


class ExtractionError(Exception):
    """Raised when extraction or validation of extracted data fails."""


class ExtractedEntity(BaseModel):
    """Intermediate entity representation produced by an EntityExtractor."""

    canonical_name: str = Field(..., min_length=1)
    entity_type: EntityType
    aliases: list[str] = Field(default_factory=list)
    description: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    mentions: list[str] = Field(default_factory=list)


class ExtractedClaim(BaseModel):
    """Intermediate claim representation produced by a ClaimExtractor."""

    statement: str = Field(..., min_length=1)
    speaker_or_source: str = Field(..., min_length=1)
    referenced_entity_names: list[str] = Field(default_factory=list)
    timestamp: datetime | None = None
    time_range_end: datetime | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)
    page_number: int | None = Field(default=None, ge=1)


class ExtractedEvent(BaseModel):
    """Intermediate event representation produced by an EventExtractor."""

    description: str = Field(..., min_length=1)
    participant_names: list[str] = Field(default_factory=list)
    location_name: str | None = None
    timestamp: datetime | None = None
    time_range_end: datetime | None = None
    time_expression: str | None = Field(
        default=None,
        description="Original approximate or relative time expression, e.g. 'an hour later'.",
    )
    supporting_claim_indices: list[int] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class EntityExtractor(ABC):
    """Abstract interface for extracting entities from an EvidenceDocument."""

    @abstractmethod
    def extract(self, document: EvidenceDocument) -> list[ExtractedEntity]:
        """Extract candidate entities from a document."""


class ClaimExtractor(ABC):
    """Abstract interface for extracting attributed claims from an EvidenceDocument."""

    @abstractmethod
    def extract(self, document: EvidenceDocument) -> list[ExtractedClaim]:
        """Extract attributed claims with provenance from a document."""


class EventExtractor(ABC):
    """Abstract interface for extracting timeline events from a document and its claims."""

    @abstractmethod
    def extract(
        self, document: EvidenceDocument, claims: list[ExtractedClaim]
    ) -> list[ExtractedEvent]:
        """Extract candidate timeline events supported by extracted claims."""

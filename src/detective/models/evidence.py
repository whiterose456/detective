"""Models for original evidence documents and attributed claims."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


def _require_timezone_aware(dt: datetime | None) -> datetime | None:
    """Ensure any provided datetime is timezone-aware for deterministic comparisons."""
    if dt is not None and (dt.tzinfo is None or dt.utcoffset() is None):
        raise ValueError("Datetime must be timezone-aware (e.g. UTC).")
    return dt


class DocumentType(StrEnum):
    """Supported types of raw evidence documents."""

    INTERVIEW = "interview"
    EMAIL = "email"
    CHAT = "chat"
    CCTV_REPORT = "cctv_report"
    INCIDENT_REPORT = "incident_report"
    TIMELINE = "timeline"
    OTHER = "other"


class EvidenceDocument(BaseModel):
    """Represents an original, unmodified evidence document in a case file."""

    document_id: str = Field(..., min_length=1, description="Unique document identifier.")
    case_id: str = Field(..., min_length=1, description="Identifier of the parent case.")
    name: str = Field(..., min_length=1, description="Human-readable document name.")
    document_type: DocumentType = Field(..., description="Category of the evidence document.")
    content: str = Field(..., min_length=1, description="Original text or content reference.")
    source_metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Origin metadata such as author, file path, or collection method.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timezone-aware creation or ingestion timestamp.",
    )

    @field_validator("created_at")
    @classmethod
    def validate_created_at_tz(cls, v: datetime) -> datetime:
        res = _require_timezone_aware(v)
        assert res is not None
        return res


class EvidenceClaim(BaseModel):
    """Represents a statement or assertion attributed to a specific source.

    Claims are never automatically treated as verified facts.
    """

    claim_id: str = Field(..., min_length=1, description="Unique claim identifier.")
    case_id: str = Field(..., min_length=1, description="Identifier of the parent case.")
    document_id: str = Field(..., min_length=1, description="Source EvidenceDocument ID.")
    statement: str = Field(..., min_length=1, description="Original statement or quote.")
    speaker_or_source: str = Field(
        ..., min_length=1, description="Witness, author, or system that made the claim."
    )
    referenced_entity_ids: list[str] = Field(
        default_factory=list,
        description="IDs of entities referenced in this claim.",
    )
    timestamp: datetime | None = Field(
        default=None,
        description="Optional timezone-aware timestamp or start of a time range.",
    )
    time_range_end: datetime | None = Field(
        default=None,
        description="Optional timezone-aware end of a time range.",
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional extraction confidence score (0.0 to 1.0).",
    )
    is_verified: bool = Field(
        default=False,
        description="Whether this claim has been independently verified. Defaults to False.",
    )

    @field_validator("timestamp", "time_range_end")
    @classmethod
    def validate_timestamps_tz(cls, v: datetime | None) -> datetime | None:
        return _require_timezone_aware(v)

    @model_validator(mode="after")
    def validate_time_range(self) -> "EvidenceClaim":
        if self.time_range_end is not None and self.timestamp is None:
            raise ValueError("time_range_end cannot be set without a start timestamp.")
        if (
            self.timestamp is not None
            and self.time_range_end is not None
            and self.time_range_end < self.timestamp
        ):
            raise ValueError("time_range_end must be greater than or equal to timestamp.")
        return self

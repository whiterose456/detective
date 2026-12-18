"""Models for reconstructed timeline events."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator, model_validator

from detective.models.evidence import _require_timezone_aware


class VerificationStatus(StrEnum):
    """Verification state of a reconstructed timeline event."""

    UNVERIFIED = "unverified"
    CORROBORATED = "corroborated"
    DISPUTED = "disputed"
    VERIFIED = "verified"


class TimelineEvent(BaseModel):
    """Represents an event that the investigation believes may have occurred."""

    event_id: str = Field(..., min_length=1, description="Unique event identifier.")
    case_id: str = Field(..., min_length=1, description="Identifier of the parent case.")
    description: str = Field(..., min_length=1, description="Description of the event.")
    related_entity_ids: list[str] = Field(
        default_factory=list,
        description="IDs of entities involved in this event.",
    )
    timestamp: datetime | None = Field(
        default=None,
        description="Known or estimated timezone-aware timestamp.",
    )
    time_range_end: datetime | None = Field(
        default=None,
        description="Optional timezone-aware end of an estimated time window.",
    )
    supporting_claim_ids: list[str] = Field(
        default_factory=list,
        description="IDs of EvidenceClaim records supporting this event.",
    )
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.UNVERIFIED,
        description="Current verification status of the event.",
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional confidence score (0.0 to 1.0); distinct from truth.",
    )

    @field_validator("timestamp", "time_range_end")
    @classmethod
    def validate_timestamps_tz(cls, v: datetime | None) -> datetime | None:
        return _require_timezone_aware(v)

    @model_validator(mode="after")
    def validate_time_range(self) -> "TimelineEvent":
        if self.time_range_end is not None and self.timestamp is None:
            raise ValueError("time_range_end cannot be set without a start timestamp.")
        if (
            self.timestamp is not None
            and self.time_range_end is not None
            and self.time_range_end < self.timestamp
        ):
            raise ValueError("time_range_end must be greater than or equal to timestamp.")
        return self

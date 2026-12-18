"""Models for final investigation reports, findings, suspects, and contradictions."""

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from detective.models.evidence import _require_timezone_aware


class FindingCategory(StrEnum):
    """Epistemic category of an investigative finding."""

    VERIFIED_FACT = "verified_fact"
    ATTRIBUTED_CLAIM = "attributed_claim"
    ASSUMPTION = "assumption"
    SPECULATION = "speculation"


class Finding(BaseModel):
    """A specific finding within an investigation report."""

    finding_id: str = Field(..., min_length=1, description="Unique finding identifier.")
    statement: str = Field(..., min_length=1, description="The finding statement.")
    category: FindingCategory = Field(
        ...,
        description="Distinguishes verified facts from claims, assumptions, and speculation.",
    )
    supporting_document_ids: list[str] = Field(
        default_factory=list,
        description="IDs of supporting EvidenceDocument records.",
    )
    supporting_claim_ids: list[str] = Field(
        default_factory=list,
        description="IDs of supporting EvidenceClaim records.",
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional confidence score (0.0 to 1.0).",
    )


class SuspectAssessment(BaseModel):
    """Evaluation of a suspect's motive, opportunity, and alibi."""

    entity_id: str = Field(..., min_length=1, description="Entity ID of the suspect.")
    name: str = Field(..., min_length=1, description="Canonical name of the suspect.")
    motive: str | None = Field(default=None, description="Assessed motive, if any.")
    opportunity: str | None = Field(default=None, description="Assessed opportunity, if any.")
    alibi: str | None = Field(default=None, description="Claimed alibi, if any.")
    alibi_status: str | None = Field(
        default=None,
        description="Assessment of the alibi (e.g. verified, unverified, contradicted).",
    )
    likelihood: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional assessed likelihood (0.0 to 1.0).",
    )
    supporting_claim_ids: list[str] = Field(
        default_factory=list,
        description="IDs of claims informing this assessment.",
    )


class Contradiction(BaseModel):
    """A detected conflict between two or more claims."""

    contradiction_id: str = Field(..., min_length=1, description="Unique contradiction identifier.")
    description: str = Field(..., min_length=1, description="Explanation of the conflict.")
    claim_ids: list[str] = Field(
        ...,
        min_length=2,
        description="IDs of the conflicting EvidenceClaim records (at least two).",
    )
    severity: str | None = Field(default=None, description="Optional severity level.")


class InvestigationReport(BaseModel):
    """Final structured output of an investigation."""

    case_id: str = Field(..., min_length=1, description="Identifier of the investigated case.")
    summary: str = Field(..., min_length=1, description="Executive summary of the investigation.")
    findings: list[Finding] = Field(
        default_factory=list,
        description="Categorized findings with source references.",
    )
    supporting_document_ids: list[str] = Field(
        default_factory=list,
        description="IDs of all EvidenceDocument records cited in the report.",
    )
    suspects: list[SuspectAssessment] = Field(
        default_factory=list,
        description="Assessments of relevant suspects.",
    )
    contradictions: list[Contradiction] = Field(
        default_factory=list,
        description="Contradictions identified across claims.",
    )
    unresolved_questions: list[str] = Field(
        default_factory=list,
        description="Open questions or gaps remaining in the evidence.",
    )
    confidence_explanation: str = Field(
        ...,
        min_length=1,
        description="Explanation of overall confidence and key uncertainties.",
    )
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timezone-aware timestamp when the report was generated.",
    )

    @field_validator("generated_at")
    @classmethod
    def validate_generated_at_tz(cls, v: datetime) -> datetime:
        res = _require_timezone_aware(v)
        assert res is not None
        return res

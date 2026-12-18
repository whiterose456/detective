"""Tests for InvestigationReport, Finding, SuspectAssessment, and Contradiction."""

import pytest
from pydantic import ValidationError

from detective.models import (
    Contradiction,
    Finding,
    FindingCategory,
    InvestigationReport,
    SuspectAssessment,
)


def test_create_valid_investigation_report() -> None:
    finding = Finding(
        finding_id="find-001",
        statement="Badge logs show Daniel's card was used at 21:02 UTC.",
        category=FindingCategory.VERIFIED_FACT,
        supporting_document_ids=["doc-badge-log"],
        supporting_claim_ids=["claim-010"],
        confidence=0.99,
    )
    suspect = SuspectAssessment(
        entity_id="ent-daniel",
        name="Daniel Reyes",
        motive="Access to prototype files",
        opportunity="Present on Floor 3 at 21:02 UTC",
        alibi="Claimed to be at downtown cafe",
        alibi_status="contradicted",
        likelihood=0.82,
        supporting_claim_ids=["claim-001", "claim-010"],
    )
    contradiction = Contradiction(
        contradiction_id="contra-001",
        description="Witness B places Daniel at a cafe at 21:00, conflicting with Witness A.",
        claim_ids=["claim-a", "claim-b"],
        severity="high",
    )
    report = InvestigationReport(
        case_id="case-missing-laptop",
        summary="Evidence points to Daniel Reyes, though Witness B's statement remains unresolved.",
        findings=[finding],
        supporting_document_ids=["doc-badge-log", "doc-001"],
        suspects=[suspect],
        contradictions=[contradiction],
        unresolved_questions=["Could someone else have borrowed Daniel's badge?"],
        confidence_explanation="High confidence in badge log timestamp; moderate overall confidence due to conflicting witness alibi.",
    )
    assert report.case_id == "case-missing-laptop"
    assert report.findings[0].category == FindingCategory.VERIFIED_FACT
    assert report.generated_at.tzinfo is not None


def test_contradiction_requires_at_least_two_claims() -> None:
    with pytest.raises(ValidationError):
        Contradiction(
            contradiction_id="contra-bad",
            description="Only one claim provided.",
            claim_ids=["claim-only-one"],
        )


def test_report_requires_confidence_explanation() -> None:
    with pytest.raises(ValidationError):
        InvestigationReport(
            case_id="case-001",
            summary="Summary",
            confidence_explanation="",
        )

"""InvestigationEngine orchestrating timeline, contradictions, graph, and suspects."""

from detective.engine.contradictions import ContradictionDetector
from detective.engine.relationships import EvidenceGraph
from detective.engine.suspects import SuspectEvaluator
from detective.engine.timeline import TimelineReconstructor
from detective.models.events import TimelineEvent
from detective.models.investigation import Finding, FindingCategory, InvestigationReport
from detective.storage.repository import EvidenceRepository


class InvestigationEngine:
    """Coordinates deterministic investigative analysis over an EvidenceRepository."""

    def __init__(
        self,
        repository: EvidenceRepository,
        *,
        timeline_reconstructor: TimelineReconstructor | None = None,
        contradiction_detector: ContradictionDetector | None = None,
        suspect_evaluator: SuspectEvaluator | None = None,
    ) -> None:
        self.repository = repository
        self.timeline = timeline_reconstructor or TimelineReconstructor()
        self.contradictions = contradiction_detector or ContradictionDetector()
        self.suspects = suspect_evaluator or SuspectEvaluator()

    def investigate(
        self,
        case_id: str,
        events: list[TimelineEvent] | None = None,
    ) -> InvestigationReport:
        """Run deterministic analysis for case_id and produce an InvestigationReport."""
        docs = self.repository.list_documents_by_case(case_id)
        entities = self.repository.list_entities_by_case(case_id)
        claims = [
            claim
            for doc in docs
            for claim in self.repository.list_claims_by_document(doc.document_id)
        ]
        case_events = [e for e in (events or []) if e.case_id == case_id]

        timeline_result = self.timeline.reconstruct(case_events, claims)
        detected_contradictions = self.contradictions.detect(claims, entities)
        _graph = EvidenceGraph(entities, claims, case_events)
        suspect_assessments = self.suspects.evaluate(
            entities, claims, detected_contradictions
        )

        findings: list[Finding] = []
        for idx, claim in enumerate(claims, start=1):
            category = (
                FindingCategory.VERIFIED_FACT
                if claim.is_verified
                else FindingCategory.ATTRIBUTED_CLAIM
            )
            findings.append(
                Finding(
                    finding_id=f"find-{idx:03d}",
                    statement=f"{claim.speaker_or_source}: {claim.statement}",
                    category=category,
                    supporting_document_ids=[claim.document_id],
                    supporting_claim_ids=[claim.claim_id],
                    confidence=claim.confidence,
                )
            )

        unresolved: list[str] = []
        if not claims:
            unresolved.append("No claims have been extracted for this case yet.")
        if timeline_result.undated_events:
            unresolved.append(
                f"{len(timeline_result.undated_events)} event(s) lack exact timestamps."
            )
        for contra in detected_contradictions:
            unresolved.append(f"Resolve contradiction {contra.contradiction_id}: {contra.description}")

        verified_count = sum(1 for c in claims if c.is_verified)
        summary = (
            f"Analyzed {len(docs)} document(s), {len(entities)} entity(ies), "
            f"{len(claims)} claim(s), and {len(case_events)} event(s). "
            f"Detected {len(detected_contradictions)} potential contradiction(s)."
        )
        confidence_explanation = (
            f"{verified_count} of {len(claims)} claim(s) are independently verified; "
            f"remaining claims are preserved as attributed statements."
        )

        return InvestigationReport(
            case_id=case_id,
            summary=summary,
            findings=findings,
            supporting_document_ids=sorted({d.document_id for d in docs}),
            suspects=suspect_assessments,
            contradictions=detected_contradictions,
            unresolved_questions=unresolved,
            confidence_explanation=confidence_explanation,
        )

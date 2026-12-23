"""Deterministic, evidence-grounded suspect assessment."""

from detective.models.entities import Entity, EntityType
from detective.models.evidence import EvidenceClaim
from detective.models.investigation import Contradiction, SuspectAssessment


class SuspectEvaluator:
    """Evaluates person entities without assigning arbitrary guilt scores."""

    def evaluate(
        self,
        entities: list[Entity],
        claims: list[EvidenceClaim],
        contradictions: list[Contradiction],
    ) -> list[SuspectAssessment]:
        assessments: list[SuspectAssessment] = []
        contradicted_claim_ids = {cid for c in contradictions for cid in c.claim_ids}

        for entity in entities:
            if entity.entity_type != EntityType.PERSON:
                continue

            related_claims = [
                c for c in claims if entity.entity_id in c.referenced_entity_ids
            ]
            motive_claims = [
                c.statement for c in related_claims if any(k in c.statement.lower() for k in ("motive", "argued", "owed", "angry", "access"))
            ]
            opportunity_claims = [
                c.statement for c in related_claims if any(k in c.statement.lower() for k in ("entered", "seen", "badged", "present", "at the"))
            ]
            alibi_claims = [
                c for c in related_claims if any(k in c.statement.lower() for k in ("alibi", "cafe", "home", "away", "was at"))
            ]

            alibi_text = "; ".join(c.statement for c in alibi_claims) if alibi_claims else None
            if not alibi_claims:
                alibi_status = "none_provided"
            elif any(c.claim_id in contradicted_claim_ids for c in alibi_claims):
                alibi_status = "contradicted"
            elif any(c.is_verified for c in alibi_claims):
                alibi_status = "verified"
            else:
                alibi_status = "unverified"

            assessments.append(
                SuspectAssessment(
                    entity_id=entity.entity_id,
                    name=entity.canonical_name,
                    motive="; ".join(motive_claims) if motive_claims else None,
                    opportunity="; ".join(opportunity_claims) if opportunity_claims else None,
                    alibi=alibi_text,
                    alibi_status=alibi_status,
                    likelihood=None,
                    supporting_claim_ids=[c.claim_id for c in related_claims],
                )
            )

        return assessments

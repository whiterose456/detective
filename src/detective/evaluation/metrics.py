"""Deterministic evaluation metrics for Detective AI case studies."""

import json
from pathlib import Path

from pydantic import BaseModel, Field

from detective.engine import InvestigationEngine
from detective.extraction import (
    ExtractionPipeline,
    RuleBasedClaimExtractor,
    RuleBasedEntityExtractor,
    RuleBasedEventExtractor,
)
from detective.ingestion import ingest_file
from detective.models import DocumentType
from detective.storage import Database, EvidenceRepository


class CaseEvaluationResult(BaseModel):
    """Evaluation metrics for a single mystery case."""

    case_id: str
    difficulty: str
    entity_precision: float
    entity_recall: float
    extracted_claims: int
    extracted_events: int
    detected_contradictions: int
    expected_contradictions: int
    citation_accuracy: float
    reassessment_passed: bool | None = None


class EvaluationSuiteResult(BaseModel):
    """Aggregated evaluation results across all cases."""

    cases: list[CaseEvaluationResult] = Field(default_factory=list)

    def to_markdown(self) -> str:
        lines = [
            "# Detective AI — Evaluation Report",
            "",
            "| Case | Difficulty | Entity P | Entity R | Claims | Events | Contradictions (Got/Exp) | Citation Acc | Reassessment |",
            "| :--- | :--- | ---: | ---: | ---: | ---: | :---: | ---: | :---: |",
        ]
        for c in self.cases:
            reassess = "N/A" if c.reassessment_passed is None else ("PASS" if c.reassessment_passed else "FAIL")
            lines.append(
                f"| {c.case_id} | {c.difficulty} | {c.entity_precision:.2f} | {c.entity_recall:.2f} "
                f"| {c.extracted_claims} | {c.extracted_events} "
                f"| {c.detected_contradictions}/{c.expected_contradictions} "
                f"| {c.citation_accuracy:.2f} | {reassess} |"
            )
        return "\n".join(lines)


class CaseEvaluator:
    """Runs end-to-end ingestion, extraction, and investigation against answer keys."""

    def evaluate_case(self, case_dir: Path, db_path: Path) -> CaseEvaluationResult:
        answer_key = json.loads((case_dir / "answer_key.json").read_text(encoding="utf-8"))
        case_id: str = answer_key["case_id"]

        db = Database(db_path)
        db.initialize()
        repo = EvidenceRepository(db)
        repo.create_case(case_id, case_id.replace("-", " ").title())

        doc = ingest_file(
            case_dir / "evidence.txt",
            case_id=case_id,
            document_type=DocumentType.INTERVIEW,
        )
        repo.add_document(doc)

        pipeline = ExtractionPipeline(
            entity_extractor=RuleBasedEntityExtractor(),
            claim_extractor=RuleBasedClaimExtractor(),
            event_extractor=RuleBasedEventExtractor(),
            repository=repo,
        )
        ext_res = pipeline.process_document(doc)

        report = InvestigationEngine(repo).investigate(case_id, ext_res.events)

        expected_ents = set(answer_key["expected_entities"])
        actual_ents = {e.canonical_name for e in repo.list_entities_by_case(case_id)}
        tp = len(expected_ents & actual_ents)
        precision = tp / len(actual_ents) if actual_ents else 0.0
        recall = tp / len(expected_ents) if expected_ents else 0.0

        valid_doc_ids = {d.document_id for d in repo.list_documents_by_case(case_id)}
        cited_ok = sum(
            1
            for f in report.findings
            if f.supporting_document_ids and set(f.supporting_document_ids).issubset(valid_doc_ids)
        )
        citation_acc = cited_ok / len(report.findings) if report.findings else 1.0

        reassess_passed: bool | None = None
        new_ev_path = case_dir / "new_evidence.txt"
        if new_ev_path.exists():
            new_doc = ingest_file(
                new_ev_path,
                case_id=case_id,
                document_type=DocumentType.CCTV_REPORT,
            )
            repo.add_document(new_doc)
            new_ext = pipeline.process_document(new_doc)
            updated_report = InvestigationEngine(repo).investigate(
                case_id, ext_res.events + new_ext.events
            )
            expected_after = answer_key.get("expected_contradictions_after_new_evidence", 0)
            reassess_passed = len(updated_report.contradictions) >= expected_after

        return CaseEvaluationResult(
            case_id=case_id,
            difficulty=answer_key["difficulty"],
            entity_precision=precision,
            entity_recall=recall,
            extracted_claims=len(ext_res.claims),
            extracted_events=len(ext_res.events),
            detected_contradictions=len(report.contradictions),
            expected_contradictions=answer_key["expected_contradictions"],
            citation_accuracy=citation_acc,
            reassessment_passed=reassess_passed,
        )

    def evaluate_all(self, cases_root: Path, work_dir: Path) -> EvaluationSuiteResult:
        results: list[CaseEvaluationResult] = []
        for case_dir in sorted(cases_root.iterdir()):
            if case_dir.is_dir() and (case_dir / "answer_key.json").exists():
                results.append(
                    self.evaluate_case(case_dir, work_dir / f"{case_dir.name}.db")
                )
        return EvaluationSuiteResult(cases=results)

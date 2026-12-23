"""Repository operations and cross-record validation for Detective AI."""

import json
import sqlite3
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from detective.models.entities import Entity, EntityType
from detective.models.evidence import DocumentType, EvidenceClaim, EvidenceDocument
from detective.storage.database import Database


class RepositoryError(Exception):
    """Raised on referential integrity, duplicate, or persistence errors."""


class CaseRecord(BaseModel):
    """Represents a case in the evidence store."""

    case_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvidenceRepository:
    """SQLite-backed repository for cases, documents, entities, and claims."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Cases
    # ------------------------------------------------------------------

    def create_case(
        self, case_id: str, title: str, description: str | None = None
    ) -> CaseRecord:
        record = CaseRecord(case_id=case_id, title=title, description=description)
        with self.db.transaction() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO cases (case_id, title, description, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        record.case_id,
                        record.title,
                        record.description,
                        record.created_at.isoformat(),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise RepositoryError(f"Case '{case_id}' already exists.") from exc
        return record

    def get_case(self, case_id: str) -> CaseRecord | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (case_id,)
            ).fetchone()
        if row is None:
            return None
        return CaseRecord(
            case_id=row["case_id"],
            title=row["title"],
            description=row["description"],
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def list_cases(self) -> list[CaseRecord]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM cases ORDER BY created_at ASC").fetchall()
        return [
            CaseRecord(
                case_id=r["case_id"],
                title=r["title"],
                description=r["description"],
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    def delete_case(self, case_id: str) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM cases WHERE case_id = ?", (case_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Evidence Documents
    # ------------------------------------------------------------------

    def add_document(
        self,
        doc: EvidenceDocument,
        *,
        on_duplicate: Literal["error", "skip"] = "error",
    ) -> EvidenceDocument:
        with self.db.transaction() as conn:
            case_row = conn.execute(
                "SELECT 1 FROM cases WHERE case_id = ?", (doc.case_id,)
            ).fetchone()
            if case_row is None:
                raise RepositoryError(
                    f"Cannot add document '{doc.document_id}': case '{doc.case_id}' does not exist."
                )

            existing = conn.execute(
                "SELECT * FROM evidence_documents WHERE document_id = ?",
                (doc.document_id,),
            ).fetchone()
            if existing is not None:
                if on_duplicate == "skip":
                    return self._row_to_document(existing)
                raise RepositoryError(
                    f"Duplicate document_id '{doc.document_id}' already exists."
                )

            conn.execute(
                """
                INSERT INTO evidence_documents (
                    document_id, case_id, name, document_type, content, source_metadata, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.document_id,
                    doc.case_id,
                    doc.name,
                    str(doc.document_type),
                    doc.content,
                    json.dumps(doc.source_metadata),
                    doc.created_at.isoformat(),
                ),
            )
        return doc

    def get_document(self, document_id: str) -> EvidenceDocument | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM evidence_documents WHERE document_id = ?",
                (document_id,),
            ).fetchone()
        return self._row_to_document(row) if row is not None else None

    def list_documents_by_case(self, case_id: str) -> list[EvidenceDocument]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM evidence_documents WHERE case_id = ? ORDER BY created_at ASC",
                (case_id,),
            ).fetchall()
        return [self._row_to_document(r) for r in rows]

    def delete_document(self, document_id: str) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM evidence_documents WHERE document_id = ?", (document_id,)
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Entities
    # ------------------------------------------------------------------

    def add_entity(self, entity: Entity) -> Entity:
        with self.db.transaction() as conn:
            case_row = conn.execute(
                "SELECT 1 FROM cases WHERE case_id = ?", (entity.case_id,)
            ).fetchone()
            if case_row is None:
                raise RepositoryError(
                    f"Cannot add entity '{entity.entity_id}': case '{entity.case_id}' does not exist."
                )
            try:
                conn.execute(
                    """
                    INSERT INTO entities (
                        entity_id, case_id, entity_type, canonical_name, aliases, description
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entity.entity_id,
                        entity.case_id,
                        str(entity.entity_type),
                        entity.canonical_name,
                        json.dumps(entity.aliases),
                        entity.description,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise RepositoryError(
                    f"Entity '{entity.entity_id}' already exists."
                ) from exc
        return entity

    def get_entity(self, entity_id: str) -> Entity | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM entities WHERE entity_id = ?", (entity_id,)
            ).fetchone()
        return self._row_to_entity(row) if row is not None else None

    def list_entities_by_case(self, case_id: str) -> list[Entity]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM entities WHERE case_id = ? ORDER BY canonical_name ASC",
                (case_id,),
            ).fetchall()
        return [self._row_to_entity(r) for r in rows]

    # ------------------------------------------------------------------
    # Evidence Claims
    # ------------------------------------------------------------------

    def add_claim(
        self,
        claim: EvidenceClaim,
        *,
        page_number: int | None = None,
        char_start: int | None = None,
        char_end: int | None = None,
    ) -> EvidenceClaim:
        with self.db.transaction() as conn:
            doc_row = conn.execute(
                "SELECT case_id FROM evidence_documents WHERE document_id = ?",
                (claim.document_id,),
            ).fetchone()
            if doc_row is None:
                raise RepositoryError(
                    f"Cannot add claim '{claim.claim_id}': document '{claim.document_id}' does not exist."
                )
            if doc_row["case_id"] != claim.case_id:
                raise RepositoryError(
                    f"Claim '{claim.claim_id}' case_id '{claim.case_id}' does not match "
                    f"document '{claim.document_id}' case_id '{doc_row['case_id']}'."
                )

            for ent_id in claim.referenced_entity_ids:
                ent_row = conn.execute(
                    "SELECT case_id FROM entities WHERE entity_id = ?", (ent_id,)
                ).fetchone()
                if ent_row is None:
                    raise RepositoryError(
                        f"Cannot add claim '{claim.claim_id}': referenced entity '{ent_id}' does not exist."
                    )
                if ent_row["case_id"] != claim.case_id:
                    raise RepositoryError(
                        f"Referenced entity '{ent_id}' belongs to case '{ent_row['case_id']}', "
                        f"not '{claim.case_id}'."
                    )

            try:
                conn.execute(
                    """
                    INSERT INTO evidence_claims (
                        claim_id, case_id, document_id, statement, speaker_or_source,
                        referenced_entity_ids, timestamp, time_range_end, confidence,
                        is_verified, page_number, char_start, char_end
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        claim.claim_id,
                        claim.case_id,
                        claim.document_id,
                        claim.statement,
                        claim.speaker_or_source,
                        json.dumps(claim.referenced_entity_ids),
                        claim.timestamp.isoformat() if claim.timestamp else None,
                        claim.time_range_end.isoformat() if claim.time_range_end else None,
                        claim.confidence,
                        int(claim.is_verified),
                        page_number,
                        char_start,
                        char_end,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise RepositoryError(
                    f"Claim '{claim.claim_id}' already exists."
                ) from exc
        return claim

    def get_claim(self, claim_id: str) -> EvidenceClaim | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM evidence_claims WHERE claim_id = ?", (claim_id,)
            ).fetchone()
        return self._row_to_claim(row) if row is not None else None

    def get_claim_provenance(self, claim_id: str) -> dict[str, Any] | None:
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT claim_id, document_id, speaker_or_source, statement,
                       page_number, char_start, char_end, is_verified
                FROM evidence_claims
                WHERE claim_id = ?
                """,
                (claim_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "claim_id": row["claim_id"],
            "document_id": row["document_id"],
            "speaker_or_source": row["speaker_or_source"],
            "statement": row["statement"],
            "page_number": row["page_number"],
            "char_start": row["char_start"],
            "char_end": row["char_end"],
            "is_verified": bool(row["is_verified"]),
        }

    def list_claims_by_document(self, document_id: str) -> list[EvidenceClaim]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM evidence_claims WHERE document_id = ?", (document_id,)
            ).fetchall()
        return [self._row_to_claim(r) for r in rows]

    def list_claims_by_entity(self, entity_id: str) -> list[EvidenceClaim]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM evidence_claims").fetchall()
        claims = [self._row_to_claim(r) for r in rows]
        return [c for c in claims if entity_id in c.referenced_entity_ids]

    # ------------------------------------------------------------------
    # Row Mappers
    # ------------------------------------------------------------------

    @staticmethod
    def _row_to_document(row: sqlite3.Row) -> EvidenceDocument:
        return EvidenceDocument(
            document_id=row["document_id"],
            case_id=row["case_id"],
            name=row["name"],
            document_type=DocumentType(row["document_type"]),
            content=row["content"],
            source_metadata=json.loads(row["source_metadata"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    @staticmethod
    def _row_to_entity(row: sqlite3.Row) -> Entity:
        return Entity(
            entity_id=row["entity_id"],
            case_id=row["case_id"],
            entity_type=EntityType(row["entity_type"]),
            canonical_name=row["canonical_name"],
            aliases=json.loads(row["aliases"]),
            description=row["description"],
        )

    @staticmethod
    def _row_to_claim(row: sqlite3.Row) -> EvidenceClaim:
        return EvidenceClaim(
            claim_id=row["claim_id"],
            case_id=row["case_id"],
            document_id=row["document_id"],
            statement=row["statement"],
            speaker_or_source=row["speaker_or_source"],
            referenced_entity_ids=json.loads(row["referenced_entity_ids"]),
            timestamp=datetime.fromisoformat(row["timestamp"]) if row["timestamp"] else None,
            time_range_end=(
                datetime.fromisoformat(row["time_range_end"])
                if row["time_range_end"]
                else None
            ),
            confidence=row["confidence"],
            is_verified=bool(row["is_verified"]),
        )

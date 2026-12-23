"""Loaders for ingesting .txt, .json, and .pdf evidence documents."""

import hashlib
import json
from pathlib import Path
from typing import Any

import pymupdf

from detective.models.evidence import DocumentType, EvidenceDocument

SUPPORTED_EXTENSIONS = {".txt", ".json", ".pdf"}


class IngestionError(Exception):
    """Raised when an evidence document cannot be ingested."""


def generate_document_id(case_id: str, name: str, content: str) -> str:
    """Generate a stable, deterministic document ID from case, name, and content."""
    payload = f"{case_id}\0{name}\0{content}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()[:16]
    return f"doc-{digest}"


def _read_txt(path: Path) -> tuple[str, dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise IngestionError(f"Failed to decode text file '{path}': {exc}") from exc
    if not text.strip():
        raise IngestionError(f"Text document '{path}' is empty.")
    return text, {"format": "txt"}


def _read_json(path: Path) -> tuple[str, dict[str, Any]]:
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise IngestionError(f"Failed to decode JSON file '{path}': {exc}") from exc
    if not raw.strip():
        raise IngestionError(f"JSON document '{path}' is empty.")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise IngestionError(f"Malformed JSON in '{path}': {exc}") from exc
    if parsed is None or parsed == {} or parsed == []:
        raise IngestionError(f"JSON document '{path}' contains no data.")
    return raw, {"format": "json"}


def _read_pdf(path: Path) -> tuple[str, dict[str, Any]]:
    try:
        doc = pymupdf.open(path)
    except Exception as exc:
        raise IngestionError(f"Failed to open PDF '{path}': {exc}") from exc

    try:
        if doc.page_count == 0:
            raise IngestionError(f"PDF document '{path}' has 0 pages.")

        pages: list[dict[str, Any]] = []
        chunks: list[str] = []
        cursor = 0

        for idx in range(doc.page_count):
            page = doc.load_page(idx)
            page_text = page.get_text("text")
            if chunks:
                cursor += 2  # account for "\n\n" separator
            start = cursor
            end = start + len(page_text)
            pages.append(
                {
                    "page": idx + 1,
                    "char_start": start,
                    "char_end": end,
                }
            )
            chunks.append(page_text)
            cursor = end

        full_text = "\n\n".join(chunks)
        if not full_text.strip():
            raise IngestionError(f"PDF document '{path}' contains no extractable text.")

        return full_text, {"format": "pdf", "page_count": doc.page_count, "pages": pages}
    finally:
        doc.close()


def ingest_file(
    path: str | Path,
    case_id: str,
    document_type: DocumentType,
    name: str | None = None,
    source_metadata: dict[str, Any] | None = None,
) -> EvidenceDocument:
    """Ingest a .txt, .json, or .pdf file into an EvidenceDocument."""
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        raise IngestionError(f"File not found: '{file_path}'")

    ext = file_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestionError(
            f"Unsupported file format '{ext}'. Supported formats: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    if ext == ".txt":
        content, format_meta = _read_txt(file_path)
    elif ext == ".json":
        content, format_meta = _read_json(file_path)
    else:
        content, format_meta = _read_pdf(file_path)

    doc_name = name or file_path.name
    doc_id = generate_document_id(case_id=case_id, name=doc_name, content=content)

    merged_meta: dict[str, Any] = {
        "source_path": str(file_path),
        "file_size_bytes": file_path.stat().st_size,
        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        **format_meta,
        **(source_metadata or {}),
    }

    return EvidenceDocument(
        document_id=doc_id,
        case_id=case_id,
        name=doc_name,
        document_type=document_type,
        content=content,
        source_metadata=merged_meta,
    )

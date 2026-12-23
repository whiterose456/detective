"""Tests for Phase 2 document ingestion (.txt, .json, .pdf)."""

from pathlib import Path

import pymupdf
import pytest

from detective.ingestion import IngestionError, generate_document_id, ingest_file
from detective.models import DocumentType


def test_ingest_txt_document(tmp_path: Path) -> None:
    file_path = tmp_path / "witness_a.txt"
    content = "Witness A: I saw Daniel near the server room at 21:00."
    file_path.write_text(content, encoding="utf-8")

    doc = ingest_file(
        file_path,
        case_id="case-001",
        document_type=DocumentType.INTERVIEW,
        source_metadata={"interviewer": "Det. Morales"},
    )
    assert doc.case_id == "case-001"
    assert doc.name == "witness_a.txt"
    assert doc.content == content
    assert doc.document_id == generate_document_id("case-001", "witness_a.txt", content)
    assert doc.source_metadata["format"] == "txt"
    assert doc.source_metadata["interviewer"] == "Det. Morales"


def test_ingest_json_document(tmp_path: Path) -> None:
    file_path = tmp_path / "chat_log.json"
    raw = '{"sender": "Daniel", "message": "Leaving the office now.", "time": "21:05Z"}'
    file_path.write_text(raw, encoding="utf-8")

    doc = ingest_file(file_path, case_id="case-001", document_type=DocumentType.CHAT)
    assert doc.content == raw
    assert doc.source_metadata["format"] == "json"


def test_ingest_pdf_with_page_provenance(tmp_path: Path) -> None:
    pdf_path = tmp_path / "cctv_report.pdf"
    pdf = pymupdf.open()
    page1 = pdf.new_page()
    page1.insert_text((72, 72), "Page 1: Hallway camera active.")
    page2 = pdf.new_page()
    page2.insert_text((72, 72), "Page 2: Badge swipe at 21:02 UTC.")
    pdf.save(pdf_path)
    pdf.close()

    doc = ingest_file(pdf_path, case_id="case-001", document_type=DocumentType.CCTV_REPORT)
    assert doc.source_metadata["format"] == "pdf"
    assert doc.source_metadata["page_count"] == 2
    pages = doc.source_metadata["pages"]
    assert len(pages) == 2
    assert pages[0]["page"] == 1
    assert pages[1]["page"] == 2
    assert "Hallway camera active." in doc.content
    assert "Badge swipe at 21:02 UTC." in doc.content


def test_ingest_rejects_empty_malformed_and_unsupported(tmp_path: Path) -> None:
    empty_txt = tmp_path / "empty.txt"
    empty_txt.write_text("   \n\t  ", encoding="utf-8")
    with pytest.raises(IngestionError, match="empty"):
        ingest_file(empty_txt, case_id="case-001", document_type=DocumentType.OTHER)

    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(IngestionError, match="Malformed JSON"):
        ingest_file(bad_json, case_id="case-001", document_type=DocumentType.CHAT)

    empty_json = tmp_path / "empty.json"
    empty_json.write_text("{}", encoding="utf-8")
    with pytest.raises(IngestionError, match="no data"):
        ingest_file(empty_json, case_id="case-001", document_type=DocumentType.CHAT)

    unsupported = tmp_path / "notes.docx"
    unsupported.write_text("hello", encoding="utf-8")
    with pytest.raises(IngestionError, match="Unsupported file format"):
        ingest_file(unsupported, case_id="case-001", document_type=DocumentType.OTHER)

    with pytest.raises(IngestionError, match="File not found"):
        ingest_file(tmp_path / "missing.txt", case_id="case-001", document_type=DocumentType.OTHER)

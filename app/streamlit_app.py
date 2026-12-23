"""Streamlit Investigator Interface for Detective AI.

Run with:
    streamlit run app/streamlit_app.py
"""

import tempfile
from pathlib import Path

import streamlit as st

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


def get_repository(db_path: str = "detective.db") -> EvidenceRepository:
    db = Database(db_path)
    db.initialize()
    return EvidenceRepository(db)


def main() -> None:
    st.set_page_config(page_title="Detective AI", layout="wide")
    st.title("Detective AI — Evidence-Driven Investigation")

    repo = get_repository()

    with st.sidebar:
        st.header("Cases")
        new_case_id = st.text_input("New Case ID")
        new_case_title = st.text_input("Case Title")
        if st.button("Create Case") and new_case_id and new_case_title:
            repo.create_case(new_case_id, new_case_title)
            st.success(f"Created case '{new_case_id}'")

        cases = repo.list_cases()
        case_ids = [c.case_id for c in cases]
        selected_case = st.selectbox("Select Case", case_ids) if case_ids else None

    if not selected_case:
        st.info("Create or select a case in the sidebar to begin.")
        return

    tab_docs, tab_analysis, tab_report = st.tabs(
        ["Documents & Upload", "Entities, Contradictions & Suspects", "Investigation Report"]
    )

    with tab_docs:
        uploaded = st.file_uploader("Upload Evidence (.txt, .json, .pdf)", type=["txt", "json", "pdf"])
        doc_type = st.selectbox("Document Type", [t.value for t in DocumentType])
        if uploaded is not None and st.button("Ingest & Extract"):
            with tempfile.NamedTemporaryFile(delete=False, suffix=Path(uploaded.name).suffix) as tmp:
                tmp.write(uploaded.read())
                tmp_path = Path(tmp.name)
            doc = ingest_file(
                tmp_path,
                case_id=selected_case,
                document_type=DocumentType(doc_type),
                name=uploaded.name,
            )
            repo.add_document(doc, on_duplicate="skip")
            pipeline = ExtractionPipeline(
                entity_extractor=RuleBasedEntityExtractor(),
                claim_extractor=RuleBasedClaimExtractor(),
                event_extractor=RuleBasedEventExtractor(),
                repository=repo,
            )
            res = pipeline.process_document(doc)
            st.success(
                f"Ingested '{doc.name}': {len(res.entities)} new entities, {len(res.claims)} claims."
            )

        st.subheader("Document Inventory")
        for d in repo.list_documents_by_case(selected_case):
            with st.expander(f"{d.name} ({d.document_type}) — {d.document_id}"):
                st.text(d.content)

    with tab_analysis:
        report = InvestigationEngine(repo).investigate(selected_case)
        st.subheader("Entities")
        st.json([e.model_dump(mode="json") for e in repo.list_entities_by_case(selected_case)])
        st.subheader("Contradictions")
        st.json([c.model_dump(mode="json") for c in report.contradictions])
        st.subheader("Suspect Assessments")
        st.json([s.model_dump(mode="json") for s in report.suspects])

    with tab_report:
        report = InvestigationEngine(repo).investigate(selected_case)
        st.write(report.summary)
        st.caption(report.confidence_explanation)
        st.json(report.model_dump(mode="json"))


if __name__ == "__main__":
    main()

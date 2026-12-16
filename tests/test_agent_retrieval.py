"""Tests for ranking and compact formatting of retrieved documents."""

from langchain_core.documents import Document

from src.agent.agent import _format_document_log, _rank_documents


def _document(name: str) -> Document:
    return Document(
        page_content=name,
        metadata={
            "source": f"{name}.md",
            "document_id": name,
            "chunk_index": 0,
        },
    )


def test_reciprocal_rank_fusion_deduplicates_and_limits_results() -> None:
    first = _document("first")
    shared = _document("shared")
    second = _document("second")
    third = _document("third")
    fourth = _document("fourth")
    fifth = _document("fifth")
    sixth = _document("sixth")
    seventh = _document("seventh")

    ranked = _rank_documents(
        [
            [first, shared, second],
            [shared, third, fourth],
            [fifth, sixth, seventh],
        ],
        limit=5,
    )

    names = [document.page_content for document in ranked]
    if names != ["shared", "first", "fifth", "third", "sixth"]:
        raise AssertionError(f"Unexpected fused ranking: {names}.")
    if len(names) != len(set(names)):
        raise AssertionError("The same document was returned more than once.")


def test_document_log_preview_is_limited_to_fifty_characters() -> None:
    document = Document(page_content="x" * 60, metadata={"source": "manual.md"})

    rendered = _format_document_log(document)

    if "'xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx...'" not in rendered:
        raise AssertionError("The document preview was not truncated to 50 characters.")
    if "[60 симв.]" not in rendered:
        raise AssertionError("The full document length is missing from the log entry.")

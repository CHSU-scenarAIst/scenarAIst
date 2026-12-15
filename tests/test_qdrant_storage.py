"""Tests for the Qdrant Local storage adapter."""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from qdrant_client import models

from src.agent.storage import QdrantStorage

if TYPE_CHECKING:
    from pathlib import Path

EXPECTED_DOCUMENT_COUNT = 2


class DeterministicEmbeddings(Embeddings):
    """Small deterministic embedding implementation for isolated tests."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [
            float(len(text)),
            float(sum(ord(character) for character in text) % 97),
            1.0,
        ]


def test_qdrant_add_search_filter_and_delete(tmp_path: Path) -> None:
    storage = QdrantStorage(tmp_path / "qdrant", DeterministicEmbeddings(), vector_size=3)
    try:
        storage.create_collection("documents")
        ids = storage.add_documents(
            "documents",
            [
                Document(page_content="alpha", metadata={"kind": "target"}),
                Document(page_content="beta", metadata={"kind": "other"}),
            ],
        )
        if len(ids) != EXPECTED_DOCUMENT_COUNT:
            raise AssertionError(f"Ожидались два ID документов, получено: {len(ids)}.")

        filtered = storage.search(
            "documents",
            "alpha",
            limit=5,
            filter=models.Filter(
                must=[
                    models.FieldCondition(
                        key="metadata.kind",
                        match=models.MatchValue(value="target"),
                    )
                ]
            ),
        )
        if len(filtered) != 1 or filtered[0].page_content != "alpha":
            raise AssertionError("Фильтр Qdrant не ограничил результаты ожидаемым документом.")

        loaded = storage.get_by_ids("documents", ids)
        if {document.page_content for document in loaded} != {"alpha", "beta"}:
            raise AssertionError("Qdrant не вернул документы по идентификаторам.")

        storage.delete_documents("documents", [ids[0]])
        remaining = storage.get_by_ids("documents", ids)
        if len(remaining) != 1 or remaining[0].page_content != "beta":
            raise AssertionError("Удаление документа по ID не сработало.")
    finally:
        storage.close()


def test_qdrant_local_persists_after_restart(tmp_path: Path) -> None:
    path = tmp_path / "qdrant"
    storage = QdrantStorage(path, DeterministicEmbeddings(), vector_size=3)
    storage.create_collection("documents")
    ids = storage.add_documents("documents", [Document(page_content="persist me")])
    storage.close()

    reopened = QdrantStorage(path, DeterministicEmbeddings(), vector_size=3)
    try:
        if not reopened.collection_exists("documents"):
            raise AssertionError("Коллекция не сохранилась после перезапуска клиента.")
        loaded = reopened.get_by_ids("documents", ids)
        if len(loaded) != 1 or loaded[0].page_content != "persist me":
            raise AssertionError("Данные не сохранились после перезапуска клиента.")
    finally:
        reopened.close()

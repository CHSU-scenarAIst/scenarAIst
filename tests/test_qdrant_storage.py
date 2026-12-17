"""Tests for the Qdrant Local storage adapter."""

from collections.abc import Iterator
from typing import TYPE_CHECKING

import pytest
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from qdrant_client import models

from src.agent.storage import QdrantStorage
from tests.assertions import check

if TYPE_CHECKING:
    from pathlib import Path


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


def create_populated_storage(path: Path) -> tuple[QdrantStorage, list[str]]:
    """Create a collection with two documents for storage tests."""
    storage = QdrantStorage(path, DeterministicEmbeddings(), vector_size=3)
    storage.create_collection("documents")
    ids = storage.add_documents(
        "documents",
        [
            Document(page_content="alpha", metadata={"kind": "target"}),
            Document(page_content="beta", metadata={"kind": "other"}),
        ],
    )
    return storage, ids


@pytest.fixture
def populated_storage(tmp_path: Path) -> Iterator[tuple[QdrantStorage, list[str]]]:
    # Arrange
    storage, ids = create_populated_storage(tmp_path / "qdrant")

    # Act
    yield storage, ids

    # Cleanup
    storage.close()


def test_qdrant_search_filters_by_metadata(
    populated_storage: tuple[QdrantStorage, list[str]],
) -> None:
    # Arrange
    storage, _ = populated_storage
    search_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="metadata.kind",
                match=models.MatchValue(value="target"),
            )
        ]
    )

    # Act
    results = storage.search("documents", "alpha", limit=5, filter=search_filter)

    # Assert
    check(len(results) == 1, "Фильтр Qdrant должен вернуть один документ.")
    check(
        results[0].page_content == "alpha",
        "Фильтр Qdrant вернул документ, не соответствующий условию.",
    )


def test_qdrant_get_by_ids_returns_saved_documents(
    populated_storage: tuple[QdrantStorage, list[str]],
) -> None:
    # Arrange
    storage, ids = populated_storage

    # Act
    loaded = storage.get_by_ids("documents", ids)

    # Assert
    check(
        {document.page_content for document in loaded} == {"alpha", "beta"},
        "Qdrant не вернул документы по идентификаторам.",
    )


def test_qdrant_delete_documents_removes_selected_id(
    populated_storage: tuple[QdrantStorage, list[str]],
) -> None:
    # Arrange
    storage, ids = populated_storage

    # Act
    storage.delete_documents("documents", [ids[0]])
    remaining = storage.get_by_ids("documents", ids)

    # Assert
    check(len(remaining) == 1, "После удаления должен остаться один документ.")
    check(
        remaining[0].page_content == "beta",
        "Удаление по ID оставило неверный документ.",
    )


def test_qdrant_local_persists_after_restart(tmp_path: Path) -> None:
    # Arrange
    path = tmp_path / "qdrant"
    storage = QdrantStorage(path, DeterministicEmbeddings(), vector_size=3)
    storage.create_collection("documents")
    ids = storage.add_documents("documents", [Document(page_content="persist me")])
    storage.close()

    # Act
    reopened = QdrantStorage(path, DeterministicEmbeddings(), vector_size=3)
    try:
        collection_exists = reopened.collection_exists("documents")
        loaded = reopened.get_by_ids("documents", ids)

        # Assert
        check(collection_exists, "Коллекция не сохранилась после перезапуска клиента.")
        check(len(loaded) == 1, "После перезапуска ожидался один документ.")
        check(
            loaded[0].page_content == "persist me",
            "Данные не сохранились после перезапуска клиента.",
        )
    finally:
        reopened.close()

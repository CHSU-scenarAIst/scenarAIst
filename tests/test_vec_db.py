"""Регрессионные тесты локальной индексации Qdrant."""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.embeddings import Embeddings
import pytest

from src.agent.vec_db import CollectionConfig, VectorStoreBuilder

if TYPE_CHECKING:
    from pathlib import Path


class DeterministicEmbeddings(Embeddings):
    """Небольшая детерминированная модель для тестов без сети."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [
            float(len(text)),
            float(sum(ord(character) for character in text) % 97),
            1.0,
        ]


def test_markdown_is_indexed_without_external_unstructured_parser(tmp_path: Path) -> None:
    collection_path = tmp_path / "datasets" / "Электроника"
    collection_path.mkdir(parents=True)
    (collection_path / "bassilisk-666.md").write_text(
        "# Колонки Bassilisk 666\n\nАктивные студийные мониторы мощностью 120 Вт.",
        encoding="utf-8",
    )
    progress: list[tuple[int, int, str]] = []
    builder = VectorStoreBuilder(
        tmp_path / "qdrant",
        vector_size=3,
        embedding_id="deterministic-test",
        progress_callback=lambda current, total, message: progress.append((current, total, message)),
    )

    try:
        builder.build(DeterministicEmbeddings(), [CollectionConfig(path=collection_path)])
        storage = builder.storage
        if storage is None:
            raise AssertionError("Qdrant storage was not initialized.")

        key = str(collection_path.resolve())
        manifest_entry = storage.manifest["collections"][key]
        collection_name = manifest_entry["collection_name"]
        count = storage.client.count(collection_name=collection_name, exact=True).count

        assert count > 0
        assert manifest_entry["document_count"] == count
        assert progress[-1][0] == progress[-1][1]
        assert "завершена" in progress[-1][2].lower()

        results = storage.search(collection_name, "Колонки Bassilisk 666", limit=3)
        assert results
        assert "Bassilisk 666" in results[0].page_content
    finally:
        builder.close()


def test_empty_source_file_does_not_create_empty_index(tmp_path: Path) -> None:
    collection_path = tmp_path / "empty-dataset"
    collection_path.mkdir()
    (collection_path / "empty.md").write_text("", encoding="utf-8")
    builder = VectorStoreBuilder(
        tmp_path / "qdrant",
        vector_size=3,
        embedding_id="deterministic-test",
    )

    with pytest.raises(RuntimeError, match="не удалось извлечь из них текст"):
        builder.build(DeterministicEmbeddings(), [CollectionConfig(path=collection_path)])

    assert builder.storage is None

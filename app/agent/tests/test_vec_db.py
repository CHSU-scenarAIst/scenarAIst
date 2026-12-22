"""Регрессионные тесты локальной индексации Qdrant."""

import hashlib
from typing import TYPE_CHECKING

import pytest
from langchain_core.embeddings import Embeddings
from pytest_check import check

from app.agent.src.config import CollectionConfig
from app.agent.src.storage import QdrantStorage
from app.agent.src.vec_db import VectorStoreBuilder

if TYPE_CHECKING:
    from pathlib import Path

    from langchain_core.documents import Document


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


def _create_collection_path(tmp_path: Path) -> Path:
    path = tmp_path / "datasets" / "Электроника"
    path.mkdir(parents=True)
    (path / "bassilisk-666.md").write_text(
        "# Колонки Bassilisk 666\n\nПаспорт устройства.",
        encoding="utf-8",
    )
    return path


def _build_config_hash(path: Path, embedding_id: str) -> str:
    files = VectorStoreBuilder._list_files(path)
    folder_hash = VectorStoreBuilder._calculate_hash(path, files)
    value = f"{folder_hash}:512:64:{embedding_id}"
    return hashlib.sha256(value.encode()).hexdigest()


def _manifest_entry(storage: QdrantStorage, key: str) -> dict[str, object]:
    entry = storage.get_collections()[key]
    if not isinstance(entry, dict):
        raise AssertionError("Некорректная запись коллекции в манифесте.")
    return entry


def test_iter_docs_assigns_stable_unique_chunk_ids(tmp_path: Path) -> None:
    # Arrange
    collection_path = tmp_path / "documents"
    collection_path.mkdir()
    document_path = collection_path / "device.md"
    document_path.write_text(
        "# Device\n\n" + " ".join(f"segment-{index}" for index in range(100)),
        encoding="utf-8",
    )
    builder = VectorStoreBuilder()
    files = [document_path]

    # Act
    documents = list(builder._iter_docs(collection_path, size=64, overlap=32, files=files))
    chunk_ids = [document.metadata["chunk_id"] for document in documents]
    repeated_chunk_ids = [
        document.metadata["chunk_id"]
        for document in builder._iter_docs(collection_path, size=64, overlap=32, files=files)
    ]

    # Assert
    check.is_true(len(documents) > 1, "Тестовый документ должен разбиваться на несколько чанков.")
    check.is_true(
        all(isinstance(chunk_id, str) and chunk_id for chunk_id in chunk_ids),
        "Каждый чанк должен иметь непустой строковый chunk_id.",
    )
    check.is_true(len(set(chunk_ids)) == len(chunk_ids), "Идентификаторы чанков должны быть уникальными.")
    check.equal(repeated_chunk_ids, chunk_ids, "Идентификаторы чанков должны быть детерминированными.")


def test_existing_empty_collection_is_reindexed_when_source_files_exist(tmp_path: Path) -> None:
    # Arrange
    collection_path = _create_collection_path(tmp_path)
    embeddings = DeterministicEmbeddings()
    storage_path = tmp_path / "qdrant"
    embedding_id = "deterministic-test"
    config_hash = _build_config_hash(collection_path, embedding_id)
    collection_key = str(collection_path.resolve())

    stale_storage = QdrantStorage(storage_path, embeddings, dim=3)
    stale_storage.create_collection("stale_empty_collection")
    stale_storage.get_collections()[collection_key] = {
        "current_hash": config_hash,
        "collection_name": "stale_empty_collection",
        "document_count": 0,
    }
    stale_storage.save_manifest()
    stale_storage.close()

    # Act
    storage = QdrantStorage(storage_path, embeddings, dim=3)
    try:
        builder = VectorStoreBuilder()
        builder.build(
            embedding_id=embedding_id,
            collections=[CollectionConfig(path=collection_path)],
            storage=storage,
        )

        manifest_entry = _manifest_entry(storage, collection_key)
        active_name = str(manifest_entry["collection_name"])
        count = storage._client.count(collection_name=active_name, exact=True).count

        # Assert
        check.is_true(count > 0, "Существующая пустая коллекция не была переиндексирована.")
        check.is_true(active_name != "stale_empty_collection")
        check.is_true(storage.exists_and_not_empty(active_name))
        check.is_true(not storage.exists_and_not_empty("stale_empty_collection"))
    finally:
        storage.close()


def test_unchanged_collection_is_reused_on_second_build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    collection_path = _create_collection_path(tmp_path)
    storage = QdrantStorage(tmp_path / "qdrant", DeterministicEmbeddings(), dim=3)
    collection_key = str(collection_path.resolve())
    embedding_id = "deterministic-test"

    try:
        VectorStoreBuilder().build(
            embedding_id=embedding_id,
            collections=[CollectionConfig(path=collection_path)],
            storage=storage,
        )
        original_entry = _manifest_entry(storage, collection_key)
        original_name = str(original_entry["collection_name"])

        second_builder = VectorStoreBuilder()

        def fail_on_reindex(*args: object, **kwargs: object) -> str:
            pytest.fail("Неизменившаяся коллекция не должна переиндексироваться.")

        monkeypatch.setattr(second_builder, "_reindex", fail_on_reindex)

        # Act
        second_builder.build(
            embedding_id=embedding_id,
            collections=[CollectionConfig(path=collection_path)],
            storage=storage,
        )

        # Assert
        current_entry = _manifest_entry(storage, collection_key)
        current_entry = _manifest_entry(storage, collection_key)
        check.is_true(current_entry["collection_name"] == original_name)
        check.is_true(storage.exists_and_not_empty(original_name))
        check.is_true(storage._client.count(collection_name=original_name, exact=True).count > 0)
        check.is_true(len(second_builder.retrievers) == 1)
    finally:
        storage.close()


def test_failed_reindex_keeps_previous_collection_and_manifest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    collection_path = _create_collection_path(tmp_path)
    storage = QdrantStorage(tmp_path / "qdrant", DeterministicEmbeddings(), dim=3)
    collection_key = str(collection_path.resolve())
    embedding_id = "deterministic-test"

    try:
        VectorStoreBuilder().build(
            embedding_id=embedding_id,
            collections=[CollectionConfig(path=collection_path)],
            storage=storage,
        )
        original_entry = _manifest_entry(storage, collection_key)
        original_name = str(original_entry["collection_name"])

        (collection_path / "bassilisk-666.md").write_text(
            "# Изменённый документ\n\nНовое содержимое.",
            encoding="utf-8",
        )

        def fail_to_add_documents(name: str, documents: list[Document]) -> list[str]:
            raise RuntimeError("Тестовая ошибка записи.")

        monkeypatch.setattr(storage, "add_documents", fail_to_add_documents)

        # Act / Assert
        with pytest.raises(RuntimeError, match="Тестовая ошибка записи"):
            VectorStoreBuilder().build(
                embedding_id=embedding_id,
                collections=[CollectionConfig(path=collection_path)],
                storage=storage,
            )

        current_entry = _manifest_entry(storage, collection_key)
        check.is_true(current_entry["collection_name"] == original_name)
        check.is_true(storage.exists_and_not_empty(original_name))
        check.is_true(storage._client.count(collection_name=original_name, exact=True).count > 0)

        expected_new_name = (
            "collection_"
            + hashlib.sha256(collection_key.encode("utf-8")).hexdigest()[:12]
            + "_"
            + _build_config_hash(collection_path, embedding_id)[:16]
        )
        check.is_true(not storage.exists_and_not_empty(expected_new_name))
    finally:
        storage.close()

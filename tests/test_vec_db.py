"""Регрессионные тесты локальной индексации Qdrant."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import pytest
from langchain_core.embeddings import Embeddings

from src.agent.storage import QdrantStorage
from src.agent.vec_db import CollectionConfig, VectorStoreBuilder

if TYPE_CHECKING:
    from pathlib import Path


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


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

        check(count > 0, "Qdrant не сохранил ни одного фрагмента.")
        check(
            manifest_entry["document_count"] == count,
            "Количество фрагментов в манифесте не совпадает с Qdrant.",
        )
        check(
            progress[-1][0] == progress[-1][1],
            "Индексация не сообщила о завершении прогресса.",
        )
        check("завершена" in progress[-1][2].lower(), "Не получено финальное сообщение прогресса.")

        results = storage.search(collection_name, "Колонки Bassilisk 666", limit=3)
        if not results:
            raise AssertionError("Поиск по проиндексированному паспорту не вернул документы.")
        check("Bassilisk 666" in results[0].page_content, "В выдаче отсутствует ожидаемый паспорт.")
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

    check(builder.storage is None, "После ошибки индексации хранилище должно быть закрыто.")



def test_existing_empty_collection_is_reindexed_when_source_files_exist(tmp_path: Path) -> None:
    collection_path = tmp_path / "datasets" / "Электроника"
    collection_path.mkdir(parents=True)
    (collection_path / "bassilisk-666.md").write_text(
        "# Колонки Bassilisk 666\n\nПаспорт устройства.",
        encoding="utf-8",
    )
    embeddings = DeterministicEmbeddings()
    storage_path = tmp_path / "qdrant"
    embedding_id = "deterministic-test"
    folder_hash = VectorStoreBuilder._calculate_hash(collection_path)
    config_hash = hashlib.sha256(
        f"{folder_hash}:512:64:{embedding_id}".encode()
    ).hexdigest()
    collection_key = str(collection_path.resolve())

    stale_storage = QdrantStorage(storage_path, embeddings, vector_size=3)
    stale_storage.create_collection("stale_empty_collection")
    stale_storage.manifest["collections"][collection_key] = {
        "current_hash": config_hash,
        "collection_name": "stale_empty_collection",
        "document_count": 0,
    }
    stale_storage.save_manifest()
    stale_storage.close()

    builder = VectorStoreBuilder(
        storage_path,
        vector_size=3,
        embedding_id=embedding_id,
    )
    try:
        builder.build(embeddings, [CollectionConfig(path=collection_path)])
        active_storage = builder.storage
        if active_storage is None:
            raise AssertionError("Qdrant storage was not initialized.")

        manifest_entry = active_storage.manifest["collections"][collection_key]
        active_name = manifest_entry["collection_name"]
        count = active_storage.client.count(collection_name=active_name, exact=True).count
        check(count > 0, "Существующая пустая коллекция не была переиндексирована.")
        check(
            active_name != "stale_empty_collection",
            "Индекс должен быть пересоздан для обнаруженной пустой коллекции.",
        )
    finally:
        builder.close()

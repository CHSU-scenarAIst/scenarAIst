"""Регрессионные тесты локальной индексации Qdrant."""

import hashlib
from typing import TYPE_CHECKING

from langchain_core.embeddings import Embeddings
from pytest_check import check

from app.agent.src.config import CollectionConfig
from app.agent.src.storage import QdrantStorage
from app.agent.src.vec_db import VectorStoreBuilder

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


def test_existing_empty_collection_is_reindexed_when_source_files_exist(tmp_path: Path) -> None:
    # Arrange
    collection_path = tmp_path / "datasets" / "Электроника"
    collection_path.mkdir(parents=True)
    (collection_path / "bassilisk-666.md").write_text(
        "# Колонки Bassilisk 666\\n\\nПаспорт устройства.",
        encoding="utf-8",
    )
    embeddings = DeterministicEmbeddings()
    storage_path = tmp_path / "qdrant"
    embedding_id = "deterministic-test"
    folder_hash = VectorStoreBuilder._calculate_hash(collection_path)
    config_hash = hashlib.sha256(f"{folder_hash}:512:64:{embedding_id}".encode()).hexdigest()
    collection_key = str(collection_path.resolve())

    stale_storage = QdrantStorage(storage_path, embeddings, dim=3)
    stale_storage.create_collection("stale_empty_collection")
    collections = stale_storage._manifest["collections"]
    if isinstance(collections, dict):
        collections[collection_key] = {
            "current_hash": config_hash,
            "collection_name": "stale_empty_collection",
            "document_count": 0,
        }
    stale_storage.save_manifest()
    stale_storage.close()
    builder = VectorStoreBuilder()
    builder.build(
        embedding_id=embedding_id,
        collections=[CollectionConfig(path=collection_path)],
        storage=stale_storage,
    )

    # Act
    try:
        active_storage = builder._storage
        collections = active_storage._manifest["collections"]
        if not isinstance(collections, dict):
            raise RuntimeError("Некорректная структура манифеста.")
        manifest_entry = collections[collection_key]
        if not isinstance(manifest_entry, dict):
            raise RuntimeError("Некорректная запись коллекции.")
        active_name = manifest_entry["collection_name"]
        count = active_storage._client.count(collection_name=active_name, exact=True).count

        # Assert
        check.is_true(count > 0, "Существующая пустая коллекция не была переиндексирована.")
        check.is_true(
            active_name != "stale_empty_collection",
            "Индекс должен быть пересоздан для обнаруженной пустой коллекции.",
        )
    finally:
        builder._storage.close()

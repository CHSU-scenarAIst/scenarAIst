"""Векторные хранилища (обработчиков эмбеддингов)."""

import logging  # noqa: I001
from typing import TYPE_CHECKING

from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient, models

from app.agent.src.storage.base import IVectorStorage
from pathlib import Path  # noqa: TC003

if TYPE_CHECKING:
    from langchain_core.embeddings import Embeddings

    from app.agent.src.config import CollectionConfig


LOGGER = logging.getLogger(__name__)
ALLOWED_EXTS = frozenset({".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"})
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024


class QdrantStorage(IVectorStorage[QdrantVectorStore]):
    def __init__(
        self,
        cfg: CollectionConfig,
        db_path: Path,
        embeddings: Embeddings,
        dim: int,
        embedding_id: str,
    ) -> None:
        super().__init__(db_path=db_path, cfg=cfg, embedding_id=embedding_id)
        self._client = QdrantClient(path=str(self.base_path))
        self._embeddings = embeddings
        self._vector_size = dim

    def _collection_exists(self, collection_hash: str) -> bool:
        return (
            self._client.collection_exists(collection_hash)
            and self._client.count(collection_name=collection_hash, exact=True).count >= 0
        )

    def _delete_collection(self, collection_hash: str) -> None:
        self._client.delete_collection(collection_hash)
        self._stores.pop(collection_hash, None)

    def _create_store(self, collection_hash: str) -> QdrantVectorStore:
        return QdrantVectorStore(
            client=self._client,
            collection_name=collection_hash,
            embedding=self._embeddings,
            distance=models.Distance.EUCLID,
        )

    def _create_collection(self, collection_hash: str) -> bool:
        return self._client.create_collection(
            collection_name=collection_hash,
            vectors_config=models.VectorParams(
                size=self._vector_size,
                distance=models.Distance.EUCLID,
            ),
        )

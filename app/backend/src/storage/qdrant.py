import logging
import math
from typing import TYPE_CHECKING

from langchain_qdrant import QdrantVectorStore
from pydantic import FilePath  # noqa: TC002
from qdrant_client import QdrantClient, models

from src.storage.base import IVectorStorage

if TYPE_CHECKING:
    from langchain_core.embeddings import Embeddings


LOGGER = logging.getLogger(__name__)


class QdrantStorage(IVectorStorage[QdrantVectorStore]):
    def __init__(
        self,
        db_path: FilePath,
        embeddings: Embeddings,
        dim: int,
        embedding_id: str,
    ) -> None:
        super().__init__(db_path=db_path, embedding_id=embedding_id)
        self.__client = _get_client(str(self._base_path))
        self.__embeddings = embeddings
        self.__dim = dim

    def _collection_exists(self, collection_hash: str) -> bool:
        return (
            self.__client.collection_exists(collection_hash)
            and self.__client.count(collection_name=collection_hash, exact=True).count >= 0
        )

    def _delete_collection(self, collection_hash: str) -> None:
        self.__client.delete_collection(collection_hash)

    def _create_store(self, collection_hash: str) -> QdrantVectorStore:
        return QdrantVectorStore(
            client=self.__client,
            collection_name=collection_hash,
            embedding=self.__embeddings,
            distance=models.Distance.EUCLID,
        )

    def _create_collection(self, collection_hash: str) -> bool:
        return self.__client.create_collection(
            collection_name=collection_hash,
            vectors_config=models.VectorParams(
                size=self.__dim,
                distance=models.Distance.EUCLID,
            ),
        )

    @staticmethod
    def _relevance_score(score: float) -> float:
        return 1.0 - score / math.sqrt(2)


# ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy


_CLIENTS: dict[str, QdrantClient] = {}


def _get_client(key: str) -> QdrantClient:
    client = _CLIENTS.get(key)
    if client is None:
        client = QdrantClient(path=key)
        _CLIENTS[key] = client
    return client

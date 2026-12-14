"""Document ingestion and retriever construction backed by Qdrant Local."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader
from pydantic import BaseModel, Field

from src.storage.qdrant import QdrantStorage

if TYPE_CHECKING:
    from langchain_core.retrievers import BaseRetriever

LOGGER = logging.getLogger(__name__)
ALLOWED_EXTS = {".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"}
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024


class CollectionConfig(BaseModel):
    """Конфигурация коллекции документов."""

    path: Path
    top_k: int = Field(default=5, ge=1)
    chunk_size: int = Field(default=512, ge=1)
    chunk_overlap: int = Field(default=64, ge=0)


class VectorStoreBuilder:
    """Build collections and LangChain retrievers using one owned Qdrant client."""

    def __init__(self, storage_path: Path, vector_size: int) -> None:
        self.storage_path = storage_path
        self.vector_size = vector_size
        self.storage: QdrantStorage | None = None
        self.retrievers: list[BaseRetriever] = []

    def build(self, embeddings: Embeddings, collections: list[CollectionConfig]) -> None:
        if self.storage is not None:
            raise RuntimeError("Векторное хранилище уже инициализировано.")
        dimension = len(embeddings.embed_query("ScenarAIst dimension check"))
        if dimension != self.vector_size:
            raise ValueError(f"Размерность embeddings={dimension}, ожидалось {self.vector_size}.")
        self.storage = QdrantStorage(self.storage_path, embeddings, self.vector_size)
        self.retrievers.clear()
        for config in collections:
            digest = self._calculate_hash(config.path)
            key = str(config.path.resolve())
            state = self.storage.manifest["collections"].get(key, {})
            name = state.get("collection_name")
            if state.get("current_hash") != digest or not isinstance(name, str) or not self.storage.collection_exists(name):
                name = self._reindex(config, digest, key, state)
            store = self.storage.get_vector_store(name)
            self.retrievers.append(store.as_retriever(search_kwargs={"k": config.top_k}))

    def _reindex(self, config: CollectionConfig, digest: str, key: str, previous: dict) -> str:
        assert self.storage is not None
        name = "collection_" + hashlib.sha256(key.encode()).hexdigest()[:12] + "_" + digest[:16]
        documents = list(self._iter_docs(config.path, config.chunk_size, config.chunk_overlap))
        self.storage.create_collection(name, recreate=True)
        try:
            if documents:
                self.storage.add_documents(name, documents)
            self.storage.manifest["collections"][key] = {
                "current_hash": digest, "collection_name": name,
                "document_count": len(documents), "source_path": key,
            }
            self.storage.save_manifest()
        except Exception:
            self.storage.delete_collection(name)
            raise
        old_name = previous.get("collection_name")
        if isinstance(old_name, str) and old_name != name:
            self.storage.delete_collection(old_name)
        LOGGER.info("Индекс '%s' обновлён: %d фрагментов.", key, len(documents))
        return name

    def _iter_docs(self, path: Path, chunk_size: int, chunk_overlap: int) -> Iterator[Document]:
        splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for file_path in sorted(path.rglob("*")):
            if not file_path.is_file() or file_path.is_symlink() or file_path.suffix.lower() not in ALLOWED_EXTS:
                continue
            try:
                if file_path.stat().st_size > MAX_DOCUMENT_SIZE:
                    LOGGER.warning("Файл пропущен из-за размера: %s", file_path)
                    continue
                relative = file_path.relative_to(path).as_posix()
                document_id = hashlib.sha256(relative.encode()).hexdigest()
                loader = UnstructuredLoader(file_path=str(file_path))
                for document in loader.lazy_load():
                    for index, chunk in enumerate(splitter.split_documents([document])):
                        chunk.metadata = {**chunk.metadata, "document_id": document_id,
                                          "source_file": relative, "chunk_index": index}
                        yield chunk
            except Exception:
                LOGGER.exception("Не удалось обработать %s", file_path)

    @staticmethod
    def _calculate_hash(folder: Path) -> str:
        digest = hashlib.sha256()
        for file_path in sorted(folder.rglob("*")):
            if not file_path.is_file() or file_path.is_symlink() or file_path.suffix.lower() not in ALLOWED_EXTS:
                continue
            try:
                if file_path.stat().st_size > MAX_DOCUMENT_SIZE:
                    continue
                digest.update(file_path.relative_to(folder).as_posix().encode())
                with file_path.open("rb") as stream:
                    for block in iter(lambda: stream.read(65536), b""):
                        digest.update(block)
            except OSError:
                LOGGER.exception("Не удалось прочитать %s", file_path)
        return digest.hexdigest()

    def close(self) -> None:
        if self.storage is not None:
            self.storage.close()


# Backward-compatible import alias.
VectoreStoreBuilder = VectorStoreBuilder

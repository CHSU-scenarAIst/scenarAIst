"""Сборщики обработчиков эмбеддингов разных провайдеров.
- Загрузка и чанкинг документов: pdf, txt, md, csv, docx, xls, xlsx.
- Инкрементальное обновление индекса при изменении папки
- Поддержка моделей через OpenAI-совместимый (в т.ч. llama.cpp-сервер), GigaChat
- Индексация документов в векторную БД, получение контекста из векторного поиска.
"""

import hashlib
import logging
from pathlib import Path  # noqa: TC003
from typing import TYPE_CHECKING

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader
from pydantic import BaseModel, Field, field_validator

from src.agent.storage import QdrantStorage

if TYPE_CHECKING:
    from collections.abc import Iterator

    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings
    from langchain_core.retrievers import BaseRetriever

LOGGER = logging.getLogger(__name__)

ALLOWED_EXTS = {".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"}
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024


class CollectionConfig(BaseModel):
    """Конфигурация 3/3. Конфигурация одной коллекции документов для векторного поиска."""

    # ! [AI Note] В документации тип `str`.
    path: Path = Field(description="Путь к папке с документами коллекции.")
    top_k: int = Field(default=5, ge=1, description="Сколько наиболее близких чанков возвращать.")
    chunk_size: int = Field(default=512, ge=1, description="Размер чанка (в символах).")
    chunk_overlap: int = Field(default=64, ge=0, description="Перекрытие чанков для сохранения контекста.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации
    @field_validator("path")
    @classmethod
    def validate_collection_path(cls, path: Path) -> Path:
        path = path.expanduser()
        if not path.exists():
            raise ValueError(
                f"Каталог коллекции не найден: '{path}'."
                " Проверьте поле `embeddings.collections[].path` в config.yaml."
                " Относительные пути отсчитываются от рабочего каталога приложения."
            )
        if not path.is_dir():
            raise ValueError(
                f"Путь коллекции не является каталогом: '{path}'."
                " В поле `embeddings.collections[].path` укажите каталог."
            )
        return path


class VectorStoreBuilder:
    """ВекторноеХранилище. Обработчики векторного хранилища."""

    def __init__(
        self,
        storage_path: Path,
        vector_size: int,
        embedding_id: str,
    ) -> None:
        # * Путь сохранения векторного хранилища.
        self.storage_path = storage_path
        # * Размерность вектора эмбеддинга.
        self.vector_size = vector_size
        # * ID эмбеддинга.
        self.embedding_id = embedding_id
        # * Хранилище эмбеддингов.
        self.storage: QdrantStorage | None = None
        # * Обработчики эмбеддингов.
        self.retrievers: list[BaseRetriever] = []

    def build(self, embeddings: Embeddings, collections: list[CollectionConfig]) -> None:
        """Собрать обработчики векторного хранилища."""
        if self.storage is not None:
            raise RuntimeError("Векторное хранилище уже инициализировано.")

        dimension = len(embeddings.embed_query("ScenarAIst dimension check"))
        if dimension != self.vector_size:
            raise ValueError(f"Размерность embeddings={dimension}, ожидалось {self.vector_size}.")

        storage = QdrantStorage(self.storage_path, embeddings, self.vector_size)
        self.storage = storage
        self.retrievers.clear()
        try:
            for config in collections:
                folder_hash = self._calculate_hash(config.path)
                folder_name = f"{folder_hash}:{config.chunk_size}:{config.chunk_overlap}:{self.embedding_id}"
                config_hash = hashlib.sha256(folder_name.encode()).hexdigest()
                collection_key = str(config.path.expanduser().resolve())
                state = storage.manifest["collections"].get(collection_key, {})
                if not isinstance(state, dict):
                    state = {}

                collection_name = state.get("collection_name")
                if (
                    state.get("current_hash") != config_hash
                    or not isinstance(collection_name, str)
                    or not storage.collection_exists(collection_name)
                ):
                    collection_name = self._reindex(config, config_hash, collection_key, state)

                if not isinstance(collection_name, str):
                    raise RuntimeError("Не удалось определить имя коллекции Qdrant.")
                vector_store = storage.get_vector_store(collection_name)
                self.retrievers.append(vector_store.as_retriever(search_kwargs={"k": config.top_k}))
        except Exception:
            storage.close()
            self.storage = None
            self.retrievers.clear()
            raise

    def close(self) -> None:
        """Корректно закрыть векторное хранилище."""
        if self.storage is not None:
            self.storage.close()
            self.storage = None

    def _iter_docs(self, path: Path, chunk_size: int, chunk_overlap: int) -> Iterator[Document]:
        """Загрузить документы из указанной директории."""
        # ? Сам по себе Генератор/Итератор не имеет смысла, так как приводится к list для работы Qdrant.
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        files = sorted(
            file_path
            for file_path in path.rglob("*")
            if file_path.is_file() and file_path.suffix.lower() in ALLOWED_EXTS
        )
        for file_path in files:
            if file_path.is_symlink():
                LOGGER.warning("Символическая ссылка пропущена: '%s'.", file_path)
                continue

            try:
                file_size = file_path.stat().st_size
            except OSError:
                LOGGER.exception("Не удалось получить размер файла '%s'.", file_path)
                continue

            if file_size > MAX_DOCUMENT_SIZE:
                LOGGER.warning(
                    "Файл '%s' пропущен: размер %d байт превышает лимит %d байт.",
                    file_path,
                    file_size,
                    MAX_DOCUMENT_SIZE,
                )
                continue

            try:
                relative_path = file_path.relative_to(path).as_posix()
                document_id = hashlib.sha256(relative_path.encode("utf-8")).hexdigest()
                loader = UnstructuredLoader(file_path=str(file_path))
                for document in loader.lazy_load():
                    chunks = text_splitter.split_documents([document])
                    for index, chunk in enumerate(chunks):
                        chunk.metadata = {
                            **chunk.metadata,
                            "document_id": document_id,
                            "source_file": relative_path,
                            "chunk_index": index,
                        }
                        yield chunk
            except Exception:
                LOGGER.exception("Не удалось обработать документ '%s'.", file_path)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    def _reindex(
        self,
        config: CollectionConfig,
        digest: str,
        key: str,
        previous: dict[str, object],
    ) -> str:
        if self.storage is None:
            raise RuntimeError("Векторное хранилище не инициализировано.")

        name = "collection_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12] + "_" + digest[:16]
        documents = list(self._iter_docs(config.path, config.chunk_size, config.chunk_overlap))
        self.storage.create_collection(name, recreate=True)
        try:
            if documents:
                self.storage.add_documents(name, documents)
            self.storage.manifest["collections"][key] = {
                "current_hash": digest,
                "collection_name": name,
                "document_count": len(documents),
                "source_path": key,
                "chunk_size": config.chunk_size,
                "chunk_overlap": config.chunk_overlap,
                "embedding_id": self.embedding_id,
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

    @staticmethod
    def _calculate_hash(folder_path: Path) -> str:
        """Считает хеш папки на основе относительных путей и содержимого файлов."""
        hasher = hashlib.sha256()
        for file_path in sorted(folder_path.rglob("*")):
            if (
                not file_path.is_file()
                or file_path.is_symlink()
                or file_path.suffix.lower() not in ALLOWED_EXTS
            ):
                continue

            try:
                if file_path.stat().st_size > MAX_DOCUMENT_SIZE:
                    continue
                hasher.update(file_path.relative_to(folder_path).as_posix().encode("utf-8"))
                with file_path.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(65536), b""):
                        hasher.update(chunk)
            except OSError:
                LOGGER.exception("Не удалось вычислить хеш документа '%s'.", file_path)
        return hasher.hexdigest()

"""Сборщики обработчиков эмбеддингов.
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path  # noqa: TC003 # Pydantic resolves this annotation at runtime.
from typing import TYPE_CHECKING

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader
from pydantic import BaseModel, Field, field_validator

from app.agent.src.storage import QdrantStorage

if TYPE_CHECKING:
    from collections.abc import Iterator

    from langchain_core.documents import Document
    from langchain_core.embeddings import Embeddings
    from langchain_core.retrievers import BaseRetriever

LOGGER = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]
ALLOWED_EXTS = frozenset({".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"})
# TEXT_EXTS = frozenset({".txt", ".md", ".csv"})
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024


class CollectionConfig(BaseModel):
    """Конфигурация 3/3. Конфигурация одной коллекции документов для векторного поиска."""

    # ! [AI Note] В документации тип `str`.
    path: Path = Field(description="Путь к папке с документами коллекции.")
    top_k: int = Field(default=3, ge=1, description="Сколько наиболее близких чанков возвращать.")
    chunk_size: int = Field(default=512, ge=1, description="Размер чанка (в символах).")
    chunk_overlap: int = Field(default=64, ge=0, description="Перекрытие чанков для сохранения контекста.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации
    @field_validator("path")
    @classmethod
    def validate_collection_path(cls, path: Path) -> Path:
        if not path.exists():
            raise ValueError(f"`embeddings.collections[].path` в 'config.yaml' не найден: '{path}'.")
        if not path.is_dir():
            raise ValueError(f"`embeddings.collections[].path` не является каталогом: '{path}'.")
        return path


class VectorStoreBuilder:
    """Векторное хранилище и обработчики документов для RAG."""

    def __init__(self, embedding_id: str, on_progress: ProgressCallback | None = None) -> None:
        self._embedding_id = embedding_id
        self._on_progress = on_progress

    def build(
        self,
        path: Path,
        embeddings: Embeddings,
        dim: int,
        collections: list[CollectionConfig],
    ) -> None:
        """Создать или обновить коллекции и поисковые обработчики."""
        dimension = len(embeddings.embed_query("ScenarAIst dimension check"))
        if dimension != dim:
            raise ValueError(f"Размерность embeddings={dimension}, ожидалось {dim}.")

        self._storage = QdrantStorage(path, embeddings, dim)
        prepared = [(config, self._list_files(config.path)) for config in collections]
        total_files = sum(len(files) for _, files in prepared)
        total_steps = total_files + len(prepared)
        total = max(total_steps, 1)
        self._notify_progress(0, total, f"Найдено документов: {total_files}")
        self.retrievers: list[BaseRetriever] = []

        start = 0
        processed = 0
        for config, files in prepared:
            folder_hash = self._calculate_hash(config.path, files)
            folder_name = f"{folder_hash}:{config.chunk_size}:{config.chunk_overlap}:{self._embedding_id}"
            config_hash = hashlib.sha256(folder_name.encode()).hexdigest()
            collection_key = str(config.path.expanduser().resolve())
            state = self._storage._manifest["collections"].get(collection_key, {})
            if not isinstance(state, dict):
                state = {}

            collection_name = state.get("collection_name")
            exists = isinstance(collection_name, str) and self._storage.collection_exists(collection_name)
            empty_existing_collection = False
            if files and isinstance(collection_name, str) and exists:
                empty_existing_collection = (
                    self._storage._client.count(collection_name=collection_name, exact=True).count == 0
                )
            needs_reindex = (
                state.get("current_hash") != config_hash or not exists or empty_existing_collection
            )

            if needs_reindex:
                collection_name = self._reindex(config, config_hash, state, files)
                processed += 1
                self._notify_progress(start + processed, total, collection_name)
            else:
                self._notify_progress(start + len(files), total, f"Коллекция актуальна: {config.path.name}")

            if not isinstance(collection_name, str):
                raise RuntimeError("Не удалось определить имя коллекции Qdrant.")

            start += len(files) + 1
            self._notify_progress(
                start,
                total,
                f"Коллекция готова: {config.path.name}",
            )
            vector_store = self._storage.get_vector_store(collection_name)
            self.retrievers.append(vector_store.as_retriever(search_kwargs={"k": config.top_k}))

        if total_steps == 0:
            self._notify_progress(0, 0, "Коллекции для индексации не настроены.")
        else:
            self._notify_progress(total, total, "Индексация завершена.")

    def _iter_docs(self, path: Path, size: int, overlap: int, files: list[Path]) -> Iterator[Document]:
        """Загрузить и разбить документы на фрагменты."""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=size,
            chunk_overlap=overlap,
        )

        for file_path in files:
            try:
                if file_path.is_symlink():
                    LOGGER.warning("Символическая ссылка пропущена: '%s'.", file_path)
                    continue

                file_size = file_path.stat().st_size
                if file_size > MAX_DOCUMENT_SIZE:
                    LOGGER.warning(
                        "Файл '%s' пропущен: размер %d байт превышает лимит %d байт.",
                        file_path,
                        file_size,
                        MAX_DOCUMENT_SIZE,
                    )
                    continue

                relative_path = file_path.relative_to(path).as_posix()
                document_id = hashlib.sha256(relative_path.encode("utf-8")).hexdigest()
                # source_documents: Iterable[Document]
                # if file_path.suffix.lower() in TEXT_EXTS:
                #     content = file_path.read_text(encoding="utf-8-sig")
                #     source_documents = (
                #         [Document(page_content=content, metadata={"source": str(file_path)})]
                #         if content.strip()
                #         else []
                #     )
                # else:
                loader = UnstructuredLoader(file_path=str(file_path))
                source_documents = loader.lazy_load()

                chunk_index = 0
                for document in source_documents:
                    for chunk in text_splitter.split_documents([document]):
                        chunk.metadata = {
                            **chunk.metadata,
                            "document_id": document_id,
                            "source_file": relative_path,
                            "chunk_index": chunk_index,
                        }
                        yield chunk
                        chunk_index += 1
            except Exception as e:
                LOGGER.exception("Не удалось обработать документ '%s'.", file_path, exc_info=e)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    def _notify_progress(self, current: int, total: int, message: str) -> None:
        if self._on_progress is not None:
            self._on_progress(current, total, message)

    @staticmethod
    def _list_files(path: Path) -> list[Path]:
        """Вернуть все поддерживаемые файлы каталога в стабильном порядке."""
        return sorted(
            file_path
            for file_path in path.rglob("*")
            if file_path.is_file() and file_path.suffix.lower() in ALLOWED_EXTS
        )

    def _reindex(
        self,
        c: CollectionConfig,
        digest: str,
        previous: dict[str, object],
        files: list[Path],
    ) -> str:
        if not files:
            LOGGER.warning("В каталоге '%s' нет поддерживаемых документов для индексации.", c.path)

        key = str(c.path.expanduser().resolve())
        name = "collection_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12] + "_" + digest[:16]
        docs = list(self._iter_docs(c.path, c.chunk_size, c.chunk_overlap, files))
        self._storage.create_collection(name, recreate=True)
        try:
            if docs:
                self._storage.add_documents(name, docs)

            self._storage._manifest["collections"][key] = {
                "current_hash": digest,
                "collection_name": name,
                "document_count": len(docs),
                "source_path": key,
                "chunk_size": c.chunk_size,
                "chunk_overlap": c.chunk_overlap,
                "embedding_id": self._embedding_id,
            }
            self._storage.save_manifest()
        except Exception as e:
            self._storage.delete_collection(name)
            raise e

        old_name = previous.get("collection_name")
        if isinstance(old_name, str) and old_name != name:
            self._storage.delete_collection(old_name)

        LOGGER.info("Индекс '%s' обновлён: %d фрагментов из %d файлов.", key, len(docs), len(files))
        return name

    @classmethod
    def _calculate_hash(cls, folder_path: Path, files: list[Path] | None = None) -> str:
        hasher = hashlib.sha256()
        for file_path in files if files else cls._list_files(folder_path):
            if file_path.is_symlink():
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

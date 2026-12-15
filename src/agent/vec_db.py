"""Сборщики обработчиков эмбеддингов разных провайдеров.
- Загрузка и чанкинг документов: pdf, txt, md, csv, docx, xls, xlsx.
- Инкрементальное обновление индекса при изменении папки
- Поддержка моделей через OpenAI-совместимый (в т.ч. llama.cpp-сервер), GigaChat
- Индексация документов в векторную БД, получение контекста из векторного поиска.
"""

import hashlib
import logging
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader
from pydantic import BaseModel, Field, field_validator

from src.agent.storage import QdrantStorage
from src.app_paths import resolve_application_path

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from langchain_core.embeddings import Embeddings
    from langchain_core.retrievers import BaseRetriever

LOGGER = logging.getLogger(__name__)

ALLOWED_EXTS = {".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"}
TEXT_EXTS = {".txt", ".md", ".csv"}
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024

ProgressCallback = Callable[[int, int, str], None]
FileProgressCallback = Callable[[Path], None]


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
        path = resolve_application_path(path)
        if not path.exists():
            raise ValueError(
                f"Каталог коллекции не найден: '{path}'."
                " Проверьте поле `embeddings.collections[].path` в config.yaml."
                " Относительные пути отсчитываются от каталога приложения."
            )
        if not path.is_dir():
            raise ValueError(
                f"Путь коллекции не является каталогом: '{path}'."
                " В поле `embeddings.collections[].path` укажите каталог."
            )
        return path


class VectorStoreBuilder:
    """Векторное хранилище и обработчики документов для RAG."""

    def __init__(
        self,
        storage_path: Path,
        vector_size: int,
        embedding_id: str,
        progress_callback: ProgressCallback | None = None,
    ) -> None:
        self.storage_path = storage_path
        self.vector_size = vector_size
        self.embedding_id = embedding_id
        self.progress_callback = progress_callback
        self.storage: QdrantStorage | None = None
        self.retrievers: list[BaseRetriever] = []

    def _notify_progress(self, current: int, total: int, message: str) -> None:
        if self.progress_callback is not None:
            self.progress_callback(current, total, message)

    def build(self, embeddings: Embeddings, collections: list[CollectionConfig]) -> None:
        """Создать или обновить коллекции и поисковые обработчики."""
        if self.storage is not None:
            raise RuntimeError("Векторное хранилище уже инициализировано.")

        self._notify_progress(0, 0, "Проверка модели эмбеддингов...")
        dimension = len(embeddings.embed_query("ScenarAIst dimension check"))
        if dimension != self.vector_size:
            raise ValueError(f"Размерность embeddings={dimension}, ожидалось {self.vector_size}.")

        prepared = [(config, self._list_files(config.path)) for config in collections]
        total_files = sum(len(files) for _, files in prepared)
        total_steps = total_files + len(prepared)
        progress_total = max(total_steps, 1)
        self._notify_progress(0, progress_total, f"Найдено документов: {total_files}")

        storage = QdrantStorage(self.storage_path, embeddings, self.vector_size)
        self.storage = storage
        self.retrievers.clear()
        processed_files = 0

        try:
            for config, files in prepared:
                folder_hash = self._calculate_hash(config.path, files)
                folder_name = f"{folder_hash}:{config.chunk_size}:{config.chunk_overlap}:{self.embedding_id}"
                config_hash = hashlib.sha256(folder_name.encode()).hexdigest()
                collection_key = str(config.path.expanduser().resolve())
                state = storage.manifest["collections"].get(collection_key, {})
                if not isinstance(state, dict):
                    state = {}

                collection_name = state.get("collection_name")
                collection_exists = isinstance(collection_name, str) and storage.collection_exists(
                    collection_name
                )
                empty_existing_collection = False
                if files and isinstance(collection_name, str) and collection_exists:
                    empty_existing_collection = (
                        storage.client.count(collection_name=collection_name, exact=True).count == 0
                    )
                needs_reindex = (
                    state.get("current_hash") != config_hash
                    or not collection_exists
                    or empty_existing_collection
                )

                if needs_reindex:
                    collection_name = self._reindex(
                        config,
                        config_hash,
                        state,
                        files,
                        (processed_files, progress_total),
                    )
                else:
                    self._notify_progress(
                        processed_files + len(files),
                        progress_total,
                        f"Коллекция актуальна: {config.path.name}",
                    )

                if not isinstance(collection_name, str):
                    raise RuntimeError("Не удалось определить имя коллекции Qdrant.")

                processed_files += len(files) + 1
                self._notify_progress(
                    processed_files,
                    progress_total,
                    f"Коллекция готова: {config.path.name}",
                )
                vector_store = storage.get_vector_store(collection_name)
                self.retrievers.append(vector_store.as_retriever(search_kwargs={"k": config.top_k}))

            if total_steps == 0:
                self._notify_progress(1, 1, "Коллекции для индексации не настроены.")
            else:
                self._notify_progress(progress_total, progress_total, "Индексация завершена.")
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

    @staticmethod
    def _list_files(path: Path) -> list[Path]:
        """Вернуть все поддерживаемые файлы каталога в стабильном порядке."""
        return sorted(
            file_path
            for file_path in path.rglob("*")
            if file_path.is_file() and file_path.suffix.lower() in ALLOWED_EXTS
        )

    def _iter_docs(
        self,
        path: Path,
        chunk_size: int,
        chunk_overlap: int,
        files: list[Path],
        on_file_processed: FileProgressCallback | None = None,
    ) -> Iterator[Document]:
        """Загрузить и разбить документы на фрагменты."""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

        for file_path in files:
            try:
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

                relative_path = file_path.relative_to(path).as_posix()
                document_id = hashlib.sha256(relative_path.encode("utf-8")).hexdigest()

                source_documents: Iterable[Document]
                if file_path.suffix.lower() in TEXT_EXTS:
                    content = file_path.read_text(encoding="utf-8-sig")
                    source_documents = (
                        [Document(page_content=content, metadata={"source": str(file_path)})]
                        if content.strip()
                        else []
                    )
                else:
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
            except Exception:
                LOGGER.exception("Не удалось обработать документ '%s'.", file_path)
            finally:
                if on_file_processed is not None:
                    on_file_processed(file_path)

    def _reindex(
        self,
        config: CollectionConfig,
        digest: str,
        previous: dict[str, object],
        files: list[Path],
        progress: tuple[int, int],
    ) -> str:
        if self.storage is None:
            raise RuntimeError("Векторное хранилище не инициализировано.")

        key = str(config.path.expanduser().resolve())
        progress_start, progress_total = progress
        name = "collection_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12] + "_" + digest[:16]
        processed = 0

        def on_file_processed(file_path: Path) -> None:
            nonlocal processed
            processed += 1
            self._notify_progress(
                progress_start + processed,
                progress_total,
                f"Обработка: {file_path.name}",
            )

        documents = list(
            self._iter_docs(
                config.path,
                config.chunk_size,
                config.chunk_overlap,
                files,
                on_file_processed,
            )
        )
        if files and not documents:
            raise RuntimeError(
                f"В каталоге '{config.path}' найдено {len(files)} поддерживаемых файлов, "
                "но не удалось извлечь из них текст. Проверьте кодировку и установку "
                "локальных парсеров для форматов PDF, DOCX и XLS/XLSX. "
                "Существующий индекс сохранён."
            )

        if not files:
            LOGGER.warning("В каталоге '%s' нет поддерживаемых документов для индексации.", config.path)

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

        LOGGER.info(
            "Индекс '%s' обновлён: %d фрагментов из %d файлов.",
            key,
            len(documents),
            len(files),
        )
        return name

    @classmethod
    def _calculate_hash(cls, folder_path: Path, files: list[Path] | None = None) -> str:
        """Посчитать хеш относительных путей и содержимого всех поддерживаемых файлов."""
        hasher = hashlib.sha256()
        for file_path in files if files is not None else cls._list_files(folder_path):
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

# TODO Выделить интерфейс IVectorStorage

import hashlib
import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path  # noqa: TC003
from typing import TYPE_CHECKING, Any

from langchain_core.vectorstores import VectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader

if TYPE_CHECKING:
    from collections.abc import Generator

    from langchain_core.documents import Document
    from langchain_core.retrievers import BaseRetriever

    from app.agent.src.config import CollectionConfig

LOGGER = logging.getLogger(__name__)

ALLOWED_EXTS = frozenset({".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"})
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024


class IVectorStorage[T: VectorStore](ABC):
    def __init__(self, db_path: Path, cfg: CollectionConfig, embedding_id: str) -> None:
        self.cfg = cfg
        self.embedding_id = embedding_id
        self.base_path = db_path.expanduser().resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)
        self._manifest_path = self.base_path.with_name(f"{self.base_path.name}.index.json")
        self._manifest = self.__read_manifest()
        # self._closed = False
        # кеш
        self._stores: dict[str, T] = {}

    @abstractmethod
    def _collection_exists(self, collection_hash: str) -> bool: ...
    @abstractmethod
    def _delete_collection(self, collection_hash: str) -> None: ...
    @abstractmethod
    def _create_store(self, collection_hash: str) -> T: ...
    @abstractmethod
    def _create_collection(self, collection_hash: str) -> bool: ...

    def set_collection(self, files: list[Path]) -> str | None:
        collection_key = str(self.cfg.path.expanduser().resolve())
        cfg_hash = self.__config_hash(files=files)
        entry = self.__get_collections().get(collection_key)
        if isinstance(entry, dict):
            name = entry.get("collection_name")
            if isinstance(name, str) and name and str(entry.get("current_hash", "")) != cfg_hash:
                return self._reindex(config_hash=cfg_hash, new_name=name, files=files)

        collection_hash = self.__new_collection_hash(collection_key, cfg_hash)
        _ = self._reindex(config_hash=cfg_hash, new_name=collection_hash, files=files)
        return collection_hash

    def as_retriever(self) -> list[BaseRetriever]:
        return [value.as_retriever(search_kwargs={"k": self.cfg.top_k}) for value in self._stores.values()]

    def __create(self, collection_hash: str, recreate: bool = False) -> T:
        exists = self._collection_exists(collection_hash)
        if not exists:
            exists = self._create_collection(collection_hash)
        elif recreate:
            self._delete_collection(collection_hash)

        if collection_hash not in self._stores:
            if not exists:
                raise KeyError(f"Коллекция {collection_hash!r} не существует.")
            self._stores[collection_hash] = self._create_store(collection_hash)

        return self._stores[collection_hash]

    def __config_hash(
        self,
        files: list[Path],
    ) -> str:
        """Вычислить хеш конфигурации коллекции."""
        folder_hash = self._calculate_hash(self.cfg.path, files)
        folder_name = f"{folder_hash}:{self.cfg.chunk_size}:{self.cfg.chunk_overlap}:{self.embedding_id}"
        return self.__hash(folder_name)

    # TODO не используется
    # def close(self) -> None:
    #     self._client.close()
    #     self._closed = True
    #     self._stores.clear()

    def __read_manifest(self) -> dict[str, dict[str, Any] | int]:
        if not self._manifest_path.exists():
            return {"version": 1, "collections": {}}

        value = json.loads(self._manifest_path.read_text(encoding="utf-8"))
        if (
            not isinstance(value, dict)
            or value.get("version") != 1
            or not isinstance(value.get("collections"), dict)
        ):
            raise ValueError("Некорректный манифест Qdrant.")
        return value

    def __save_manifest(self) -> None:
        self._manifest_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._manifest_path.with_suffix(self._manifest_path.suffix + ".tmp")
        content = json.dumps(self._manifest, ensure_ascii=False, indent=2) + "\n"
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(self._manifest_path)

    def __get_collections(self) -> dict[str, Any]:
        collections = self._manifest["collections"]
        if not isinstance(collections, dict):
            raise ValueError("Некорректная структура манифеста: collections.")
        return collections

    def __delete_collection(self, collection_hash: str) -> None:
        if self._collection_exists(collection_hash):
            self._delete_collection(collection_hash)
        self._stores.pop(collection_hash, None)

    def __new_collection_hash(self, collection_key: str, config_hash: str) -> str:
        return "collection_" + self.__hash(collection_key)[:12] + "_" + config_hash[:16]

    def __hash(self, key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()

    def __iter_docs(self, files: list[Path]) -> Generator[Document]:
        """Загрузить и разбить документы на фрагменты."""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.cfg.chunk_size,
            chunk_overlap=self.cfg.chunk_overlap,
        )

        for file_path in files:
            relative_path = file_path.relative_to(self.cfg.path).as_posix()
            document_id = self.__hash(relative_path)
            loader = UnstructuredLoader(file_path=str(file_path))
            source_documents = loader.lazy_load()

            chunk_index = 0
            for document in source_documents:
                for chunk in text_splitter.split_documents([document]):
                    key = f"{self.cfg.path.resolve().as_posix()}:{relative_path}:{chunk_index}"
                    chunk_id = self.__hash(key)
                    chunk.metadata = {
                        **chunk.metadata,
                        "document_id": document_id,
                        "source_file": relative_path,
                        "chunk_index": chunk_index,
                        "chunk_id": chunk_id,
                    }
                    yield chunk
                    chunk_index += 1

    @staticmethod
    def _calculate_hash(folder_path: Path, files: list[Path] | None = None) -> str:
        """Вычислить хеш по относительным путям и содержимому файлов."""
        hasher = hashlib.sha256()
        for file_path in files or []:
            rel_path = file_path.relative_to(folder_path).as_posix().encode()
            hasher.update(rel_path)
            with file_path.open("rb") as stream:
                chunks = hashlib.file_digest(stream, "sha256").digest()
                hasher.update(chunks)

        return hasher.hexdigest()

    @staticmethod
    def _list_files(path: Path) -> list[Path]:
        """Вернуть все поддерживаемые файлы каталога в стабильном порядке."""
        out: list[Path] = []
        for file_path in path.rglob("*"):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in ALLOWED_EXTS:
                LOGGER.warning("Файл '%s' пропущен: не то расширение.", file_path)
                continue
            if (file_size := file_path.stat().st_size) > MAX_DOCUMENT_SIZE:
                msg = "Файл '%s' пропущен: размер %d байт превышает лимит %d байт."
                LOGGER.warning(msg, file_path, file_size, MAX_DOCUMENT_SIZE)
                continue
            out.append(file_path)

        return sorted(out)

    def _reindex(
        self,
        config_hash: str,
        new_name: str,
        files: list[Path],
    ) -> str | None:
        """Переиндексировать коллекцию, сохранив старый индекс при ошибке."""
        key = str(self.cfg.path.expanduser().resolve())

        docs = list(self.__iter_docs(files))
        if not docs:
            LOGGER.warning("В документах каталога '%s' не найден текст для индексации.", key)

        collection = self.__create(new_name, recreate=True)
        try:
            collection.add_documents(docs)
            collections = self.__get_collections()
            collections[key] = {
                "current_hash": config_hash,
                "collection_name": new_name,
                "document_count": len(docs),
                "source_path": key,
                "chunk_size": self.cfg.chunk_size,
                "chunk_overlap": self.cfg.chunk_overlap,
                "embedding_id": self.embedding_id,
            }
            self.__save_manifest()
        except Exception as e:
            self.__delete_collection(new_name)
            LOGGER.error("Ошибка индексирования.", exc_info=e)
            return new_name

        LOGGER.info("Индекс '%s' обновлён: %d фрагментов из %d файлов.", key, len(docs), len(files))
        return new_name

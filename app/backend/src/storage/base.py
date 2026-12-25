import hashlib
import json
import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader
from pydantic import FilePath  # noqa: TC002

if TYPE_CHECKING:
    from collections.abc import Generator, Iterable

    from src.config import CollectionConfig

LOGGER = logging.getLogger(__name__)

INDEX_FORMAT_VERSION = "2"


class IVectorStorage[T: VectorStore](ABC):
    """Интерфейс векторных хранилищ."""

    __cfg: CollectionConfig

    def __init__(self, db_path: FilePath, embedding_id: str) -> None:
        self.__embedding_id = embedding_id
        self._base_path = db_path.expanduser().resolve()
        self._base_path.mkdir(parents=True, exist_ok=True)
        self.__manifest_path = self._base_path.with_name(f"{self._base_path.name}.index.json")
        self.__manifest = self.__read_manifest()
        # self._closed = False
        self.__stores: dict[str, T] = {}
        self.__top_k: dict[str, int] = {}

    @abstractmethod
    def _collection_exists(self, collection_hash: str) -> bool: ...
    @abstractmethod
    def _delete_collection(self, collection_hash: str) -> None: ...
    @abstractmethod
    def _create_store(self, collection_hash: str) -> T: ...
    @abstractmethod
    def _create_collection(self, collection_hash: str) -> bool: ...
    @abstractmethod
    def _relevance_score(self, score: float) -> float: ...

    def set_collection(self, cfg: CollectionConfig, files: list[FilePath]) -> str | None:
        """Заполнить коллекцию векторного хранилища."""
        self.__cfg = cfg
        key = str(self.__cfg.path.expanduser().resolve())
        cfg_hash = self.__config_hash(files=files)
        entry = self.__get_collections().get(key)
        old_name: str | None = None
        if isinstance(entry, dict):
            name = entry.get("collection_name")
            if isinstance(name, str) and name:
                old_name = name
                if str(entry.get("current_hash", "")) == cfg_hash and self._collection_exists(name):
                    _ = self.__create(name)
                    LOGGER.info("Индекс '%s' актуален: переиндексация не требуется.", key)
                    return name

        collection_hash = self.__new_collection_hash(key, cfg_hash)
        result = self.__reindex(config_hash=cfg_hash, new_name=collection_hash, files=files)
        if old_name is not None and old_name != collection_hash and collection_hash in self.__stores:
            self.__delete_collection(old_name)
        return result

    @property
    def has_collections(self) -> bool:
        """Есть ли загруженные коллекции."""
        return bool(self.__stores)

    def search_with_score(self, query: str) -> list[tuple[Document, float]]:
        """Найти фрагменты по всем коллекциям и отсортировать по релевантности."""
        found: dict[str, tuple[Document, float]] = {}
        for name, store in self.__stores.items():
            for doc, score in store.similarity_search_with_score(query, k=self.__top_k[name]):
                relevance = self._relevance_score(score)
                key = str(doc.metadata.get("chunk_id", doc.page_content))
                if key not in found or relevance > found[key][1]:
                    found[key] = (doc, relevance)
        return sorted(found.values(), key=lambda item: item[1], reverse=True)

    # TODO не используется
    # def close(self) -> None:
    #     self._client.close()
    #     self._closed = True
    #     self._stores.clear()

    # ! [AI Note] Секция не_добавлять_в / удалить_из diagrammy

    def __create(self, collection_hash: str, recreate: bool = False) -> T:
        exists = self._collection_exists(collection_hash)
        if exists and recreate:
            self._delete_collection(collection_hash)
            exists = False
        if not exists:
            exists = self._create_collection(collection_hash)

        if recreate:
            self.__stores.pop(collection_hash, None)

        if collection_hash not in self.__stores:
            if not exists:
                raise KeyError(f"Коллекция {collection_hash!r} не существует.")
            self.__stores[collection_hash] = self._create_store(collection_hash)

        self.__top_k[collection_hash] = self.__cfg.top_k
        return self.__stores[collection_hash]

    def __read_manifest(self) -> dict[str, dict[str, Any] | int]:
        if not self.__manifest_path.exists():
            return {"version": 1, "collections": {}}

        value = json.loads(self.__manifest_path.read_text(encoding="utf-8"))
        if (
            not isinstance(value, dict)
            or value.get("version") != 1
            or not isinstance(value.get("collections"), dict)
        ):
            raise ValueError("Некорректный манифест Qdrant.")
        return value

    def __save_manifest(self) -> None:
        self.__manifest_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.__manifest_path.with_suffix(self.__manifest_path.suffix + ".tmp")
        content = json.dumps(self.__manifest, ensure_ascii=False, indent=2) + "\n"
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(self.__manifest_path)

    def __get_collections(self) -> dict[str, Any]:
        collections = self.__manifest["collections"]
        if not isinstance(collections, dict):
            raise ValueError("Некорректная структура манифеста: collections.")
        return collections

    def __delete_collection(self, collection_hash: str) -> None:
        if self._collection_exists(collection_hash):
            self._delete_collection(collection_hash)
        self.__stores.pop(collection_hash, None)
        self.__top_k.pop(collection_hash, None)

    def __hash(self, key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()

    def __new_collection_hash(self, key: str, config_hash: str) -> str:
        return "collection_" + self.__hash(key)[:12] + "_" + config_hash[:16]

    def __config_hash(self, files: list[FilePath]) -> str:
        """Вычислить хеш конфигурации коллекции."""
        folder_hash = self._calculate_hash(self.__cfg.path, files)
        folder_name = (
            f"{INDEX_FORMAT_VERSION}:{folder_hash}:{self.__cfg.chunk_size}:"
            f"{self.__cfg.chunk_overlap}:{self.__embedding_id}"
        )
        return self.__hash(folder_name)

    @staticmethod
    def _calculate_hash(path: FilePath, files: list[FilePath] | None = None) -> str:
        """Вычислить хеш по относительным путям и содержимому файлов."""
        hasher = hashlib.sha256()
        for file_path in files or []:
            rel_path = file_path.relative_to(path).as_posix().encode()
            hasher.update(rel_path)
            with file_path.open("rb") as stream:
                chunks = hashlib.file_digest(stream, "sha256").digest()
                hasher.update(chunks)

        return hasher.hexdigest()

    def __reindex(self, config_hash: str, new_name: str, files: list[FilePath]) -> str | None:
        """Переиндексировать коллекцию, сохранив старый индекс при ошибке."""
        key = str(self.__cfg.path.expanduser().resolve())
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
            }
            self.__save_manifest()
        except Exception as e:
            self.__delete_collection(new_name)
            LOGGER.error("Ошибка индексирования.", exc_info=e)
            return new_name

        LOGGER.info("Индекс '%s' обновлён: %d фрагментов из %d файлов.", key, len(docs), len(files))
        return new_name

    def __iter_docs(self, files: list[FilePath]) -> Generator[Document]:
        """Загрузить и разбить документы на фрагменты."""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.__cfg.chunk_size,
            chunk_overlap=self.__cfg.chunk_overlap,
        )

        for file_path in files:
            relative_path = file_path.relative_to(self.__cfg.path).as_posix()
            loader = UnstructuredLoader(file_path=str(file_path))

            chunk_index = 0
            for document in self.__merge_elements(file_path, loader.lazy_load()):
                for chunk in text_splitter.split_documents([document]):
                    key = f"{self.__cfg.path.resolve().as_posix()}:{relative_path}:{chunk_index}"
                    chunk_id = self.__hash(key)
                    chunk.metadata = {
                        **chunk.metadata,
                        "chunk_id": chunk_id,
                    }
                    yield chunk
                    chunk_index += 1

    @staticmethod
    def __merge_elements(file_path: FilePath, elements: Iterable[Document]) -> list[Document]:
        """Склеить элементы Unstructured в один документ файла (иначе chunk_size не действует)."""
        parts: list[str] = []
        for element in elements:
            text = element.page_content.strip()
            if not text:
                continue
            if element.metadata.get("category") == "Title" and parts:
                parts.append("")
            parts.append(text)

        if not parts:
            return []
        return [Document(page_content="\n".join(parts), metadata={"source": str(file_path)})]

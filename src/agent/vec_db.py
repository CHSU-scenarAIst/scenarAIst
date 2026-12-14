"""Сборщики обработчиков эмбеддингов разных провайдеров.
- Загрузка и чанкинг документов: pdf, txt, md, csv, docx, xls, xlsx.
- Инкрементальное обновление индекса при изменении папки
- Поддержка моделей через OpenAI-совместимый (в т.ч. llama.cpp-сервер), GigaChat
- Индексация документов в векторную БД, получение контекста из векторного поиска.
"""

import hashlib
import logging
import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import sqlite_vec  # type: ignore[import-untyped]
from langchain.embeddings import Embeddings
from langchain_community.vectorstores import SQLiteVec
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_unstructured import UnstructuredLoader
from pydantic import BaseModel, Field

if TYPE_CHECKING:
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


class VectoreStoreBuilder:
    """ВекторноеХранилище. Обработчики векторного хранилища."""

    def __init__(self, db_path: str):
        self.db_path = db_path  # * Путь сохранения векторного хранилища.
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS collection_meta (
                    collection_path TEXT PRIMARY KEY,
                    current_hash TEXT NOT NULL,
                    active_table_name TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()

    def build(self, embeddings: Embeddings, collections: list[CollectionConfig]) -> None:
        """Собрать обработчики векторного хранилища."""
        self.embeddings = embeddings
        # SQLite connections are thread-affine. The current QML handler invokes the
        # agent synchronously on the GUI thread, so sharing this connection across
        # threads is neither needed nor safe.
        self.conn = sqlite3.connect(database=self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.enable_load_extension(True)
        sqlite_vec.load(self.conn)
        self.conn.enable_load_extension(False)

        dbs: list[tuple[SQLiteVec, int]] = []
        for c in collections:
            current_hash = self._calculate_hash(c.path)
            sqlite_db = self._get_vector_db(c.path, current_hash, c.chunk_size, c.chunk_overlap)
            dbs.append((sqlite_db, c.top_k))

        # * Обработчики эмбеддингов.
        self.retrivers: list[BaseRetriever] = [
            db.as_retriever(search_kwargs={"k": k}) for db, k in dbs
        ]

    def _iter_docs(self, path: Path, chunk_size: int, chunk_overlap: int) -> Iterator[Document]:
        """Загрузить документы из указанной директории."""
        # ? Сам по себе Генератор/Итератор не имеет смысла, так как приводится к list для работы SQLiteVec.
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        files = sorted(
            p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in ALLOWED_EXTS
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
                loader = UnstructuredLoader(file_path=str(file_path))
                for doc in loader.lazy_load():
                    yield from text_splitter.split_documents([doc])
            except Exception:
                LOGGER.exception("Не удалось обработать документ '%s'.", file_path)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации
    def _calculate_hash(self, folder_path: Path) -> str:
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
                with file_path.open("rb") as f:
                    for chunk in iter(lambda: f.read(65536), b""):
                        hasher.update(chunk)
            except OSError:
                LOGGER.exception("Не удалось вычислить хеш документа '%s'.", file_path)
        return hasher.hexdigest()

    def _get_vector_db(self, folder: Path, hash: str, size: int, overlap: int) -> SQLiteVec:
        """Возвращает имя таблицы ТОЛЬКО если хеш совпал."""
        row: dict[str, str] = self.conn.execute(
            "SELECT current_hash, active_table_name FROM collection_meta WHERE collection_path = ?",
            (str(folder),),
        ).fetchone()

        if row and row["current_hash"] == hash:
            active_table = row["active_table_name"]
            if self._is_safe_table_name(active_table):
                LOGGER.info(f"Коллекция '{folder}' не изменилась, таблица '{active_table}'.")
                return SQLiteVec(
                    table=active_table,
                    connection=self.conn,
                    embedding=self.embeddings,
                    db_file=self.db_path,
                )
            LOGGER.warning(
                "Имя таблицы '%s' в метаданных небезопасно; коллекция будет переиндексирована.",
                active_table,
            )

        short_hash = hash[:8]
        collection_id = hashlib.sha256(str(folder.resolve()).encode("utf-8")).hexdigest()[:12]
        # Never put a user-controlled folder name into an SQL identifier.
        new_table = f"collection_{collection_id}_{short_hash}"
        LOGGER.info(f"Изменения или новая коллекция в '{folder}' -> '{new_table}'...")

        docs = list(self._iter_docs(folder, size, overlap))
        sqlite_db = SQLiteVec.from_documents(
            documents=docs,
            embedding=self.embeddings,
            table=new_table,
            db_file=self.db_path,
        )
        self._update_meta_and_cleanup(folder, hash, new_table)
        return sqlite_db

    @staticmethod
    def _is_safe_table_name(table_name: str) -> bool:
        """Check identifiers accepted by SQLiteVec without SQL interpolation risk."""
        return re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}_[0-9a-f]{8}", table_name) is not None

    @staticmethod
    def _quote_identifier(identifier: str) -> str:
        """Safely quote an SQLite identifier (identifiers cannot use SQL parameters)."""
        if not identifier or "\x00" in identifier:
            raise ValueError("SQLite identifier must be non-empty and contain no NUL bytes.")
        return '"' + identifier.replace('"', '""') + '"'

    def _update_meta_and_cleanup(self, folder: Path, hash: str, table: str) -> None:
        """Обновляет указатель на активную таблицу и удаляет старую версию таблицы."""
        row = self.conn.execute(
            "SELECT active_table_name FROM collection_meta WHERE collection_path = ?",
            (folder,),
        ).fetchone()

        old_table_name = row["active_table_name"] if row else None

        self.conn.execute(
            """
            INSERT INTO collection_meta (collection_path, current_hash, active_table_name, updated_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(collection_path) DO UPDATE SET
                current_hash=excluded.current_hash,
                active_table_name=excluded.active_table_name,
                updated_at=excluded.updated_at
            """,
            (str(folder), hash, table),
        )

        if old_table_name and old_table_name != table:
            try:
                quoted_table_name = self._quote_identifier(old_table_name)
                self.conn.execute(f"DROP TABLE IF EXISTS {quoted_table_name}")
                LOGGER.info("Старая таблица '%s' удалена.", old_table_name)
            except Exception as e:
                LOGGER.warning("Не удалось удалить старую таблицу '%s'", old_table_name, exc_info=e)

        self.conn.commit()

    def close(self) -> None:
        """Close the SQLite connection owned by this builder."""
        conn = getattr(self, "conn", None)
        if conn is not None:
            conn.close()

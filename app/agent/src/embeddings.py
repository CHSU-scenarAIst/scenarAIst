"""Локальные эмбеддинги для семантического поиска.
! [AI Note]: Не добавляй в документацию этот модуль.
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

from importlib import import_module
from typing import TYPE_CHECKING, Protocol, cast

from langchain_core.embeddings import Embeddings

if TYPE_CHECKING:
    from collections.abc import Callable

DEFAULT_MODEL = "deepvk/USER2-small"
SUPPORTED_DIMENSIONS = frozenset({32, 64, 128, 256, 384})


class EmbeddingBatch(Protocol):
    def tolist(self) -> list[list[float]]: ...


class SentenceTransformer(Protocol):
    def get_embedding_dimension(self) -> int: ...

    def encode(
        self,
        texts: list[str],
        *,
        prompt_name: str,
        batch_size: int,
        normalize_embeddings: bool,
        show_progress_bar: bool,
    ) -> EmbeddingBatch: ...


class LocalTransformerEmbeddings(Embeddings):
    """Создаёт USER2-эмбеддинги на CPU с префиксами для retrieval-задач."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        *,
        dims: int,
        batch_size: int,
    ) -> None:
        if dims not in SUPPORTED_DIMENSIONS:
            supported = ", ".join(str(value) for value in sorted(SUPPORTED_DIMENSIONS))
            raise ValueError(f"Размерность USER2-small должна быть одной из: {supported}.")

        if batch_size < 1:
            raise ValueError("Размер пакета эмбеддингов должен быть положительным.")

        try:
            module = import_module("sentence_transformers")
        except ModuleNotFoundError as error:
            if error.name != "sentence_transformers":
                raise
            raise RuntimeError(
                "Не найден пакет sentence-transformers. Установите зависимости проекта командой `uv sync`."
            ) from error

        model_factory = cast("Callable[..., SentenceTransformer]", module.__dict__["SentenceTransformer"])
        self.model = model_factory(
            model_name_or_path=model_name,
            device="cpu",
            truncate_dim=dims,
        )

        actual_dim = self.model.get_embedding_dimension()
        if actual_dim != dims:
            raise ValueError(f"Модель {model_name!r} выдала размерность {actual_dim}, ожидалась {dims}.")

        self.batch_size = batch_size

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Преобразовать документы в нормализованные векторы для индексации."""
        if not texts:
            return []
        return self._encode(texts, prompt_name="search_document")

    def embed_query(self, text: str) -> list[float]:
        """Преобразовать поисковый запрос в нормализованный вектор."""
        return self._encode([text], prompt_name="search_query")[0]

    def _encode(self, texts: list[str], *, prompt_name: str) -> list[list[float]]:
        vectors: list[list[float]] = self.model.encode(
            texts,
            prompt_name=prompt_name,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).tolist()
        return vectors

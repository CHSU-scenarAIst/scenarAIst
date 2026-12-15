"""Локальные эмбеддинги Sentence Transformers для семантического поиска."""

from __future__ import annotations

from importlib import import_module
from typing import Any, cast

from langchain_core.embeddings import Embeddings

DEFAULT_SENTENCE_TRANSFORMER_MODEL = "deepvk/USER2-small"
SUPPORTED_SENTENCE_TRANSFORMER_DIMENSIONS = frozenset({32, 64, 128, 256, 384})


class SentenceTransformerEmbeddings(Embeddings):
    """Создаёт USER2-эмбеддинги на CPU с префиксами для retrieval-задач."""

    def __init__(
        self,
        model_name: str = DEFAULT_SENTENCE_TRANSFORMER_MODEL,
        *,
        dimensions: int = 384,
        batch_size: int = 4,
    ) -> None:
        if dimensions not in SUPPORTED_SENTENCE_TRANSFORMER_DIMENSIONS:
            supported = ", ".join(str(value) for value in sorted(SUPPORTED_SENTENCE_TRANSFORMER_DIMENSIONS))
            raise ValueError(f"Размерность USER2-small должна быть одной из: {supported}.")

        if batch_size < 1:
            raise ValueError("Размер пакета эмбеддингов должен быть положительным.")

        try:
            sentence_transformers = cast("Any", import_module("sentence_transformers"))
        except ModuleNotFoundError as error:
            raise RuntimeError(
                "Для локальных эмбеддингов установите дополнительную зависимость: "
                "`uv sync --extra local-embeddings`."
            ) from error

        self.model: Any = sentence_transformers.SentenceTransformer(
            model_name,
            device="cpu",
            truncate_dim=dimensions,
        )
        actual_dimension = self.model.get_sentence_embedding_dimension()
        if actual_dimension != dimensions:
            raise ValueError(
                f"Модель {model_name!r} выдала размерность {actual_dimension}, ожидалась {dimensions}."
            )

        self.batch_size = batch_size

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Преобразовать документы в нормализованные векторы для индексации."""
        if not texts:
            return []

        vectors = self.model.encode(
            texts,
            prompt_name="search_document",
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return cast("list[list[float]]", vectors.tolist())

    def embed_query(self, text: str) -> list[float]:
        """Преобразовать поисковый запрос в нормализованный вектор."""
        vectors = self.model.encode(
            [text],
            prompt_name="search_query",
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return cast("list[list[float]]", vectors.tolist())[0]

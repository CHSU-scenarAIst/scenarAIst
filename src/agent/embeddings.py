"""Локальные эмбеддинги для семантического поиска.
! [AI Note]: Не добавляй в документацию этот модуль.
"""

from langchain_core.embeddings import Embeddings

DEFAULT_MODEL = "deepvk/USER2-small"
SUPPORTED_DIMENSIONS = frozenset({32, 64, 128, 256, 384})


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
            # TODO mypy не нравится # type: ignore[import-not-found]
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            self.model = SentenceTransformer(
                model_name_or_path=model_name,
                device="cpu",
                truncate_dim=dims,
            )
        except ModuleNotFoundError as error:
            raise RuntimeError(
                "Для локальных эмбеддингов установите дополнительную зависимость: "
                "`uv sync --extra local-embeddings`."
            ) from error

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

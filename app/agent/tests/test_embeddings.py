"""Тесты локального backend эмбеддингов Sentence Transformers."""

import sys
from types import ModuleType
from typing import TYPE_CHECKING, Any, ClassVar

import pytest
from app.agent.src.embeddings import DEFAULT_MODEL, LocalTransformerEmbeddings  # type: ignore[import-untyped]
from pytest_check import check

from app.agent.src.config import CollectionConfig, EmbeddingConfig, Providers

if TYPE_CHECKING:
    from pathlib import Path

TEST_VECTOR_DIMENSION = 128
LOCAL_DEFAULT_DIMENSION = 384
REMOTE_DEFAULT_DIMENSION = 1024


class FakeBatch(list[list[float]]):
    def tolist(self) -> list[list[float]]:
        return [list(vector) for vector in self]


class FakeSentenceTransformer:
    instance: ClassVar[FakeSentenceTransformer | None] = None

    def __init__(self, model_name_or_path: str, *, device: str, truncate_dim: int) -> None:
        self.model_name = model_name_or_path
        self.device = device
        self.truncate_dim = truncate_dim
        self.calls: list[dict[str, object]] = []
        FakeSentenceTransformer.instance = self

    def get_embedding_dimension(self) -> int:
        return self.truncate_dim

    def encode(self, texts: list[str], **kwargs: Any) -> FakeBatch:
        self.calls.append(kwargs)
        return FakeBatch([[float(len(text))] * self.truncate_dim for text in texts])


def test_sentence_transformer_uses_cpu_and_retrieval_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    FakeSentenceTransformer.instance = None
    module = ModuleType("sentence_transformers")
    module.__dict__["SentenceTransformer"] = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)

    # Act
    embeddings = LocalTransformerEmbeddings(dims=TEST_VECTOR_DIMENSION, batch_size=8)
    document_vectors = embeddings.embed_documents(["doc"])
    query_vector = embeddings.embed_query("q")
    model = FakeSentenceTransformer.instance

    # Assert
    check.is_true(model is not None, "Fake SentenceTransformer не был инициализирован.")
    if model is None:
        return
    check.is_true(model.model_name == DEFAULT_MODEL, "Выбрана неожиданная модель эмбеддингов.")
    check.is_true(model.device == "cpu", "Локальная модель должна работать на CPU.")
    check.is_true(
        model.truncate_dim == TEST_VECTOR_DIMENSION,
        "Не применена настроенная размерность векторов.",
    )
    check.is_true(
        document_vectors == [[3.0] * TEST_VECTOR_DIMENSION],
        "Получен неожиданный эмбеддинг документа.",
    )
    check.is_true(
        query_vector == [1.0] * TEST_VECTOR_DIMENSION,
        "Получен неожиданный эмбеддинг запроса.",
    )
    check.is_true(model.calls[0]["prompt_name"] == "search_document", "Не применён prompt для документов.")
    check.is_true(model.calls[1]["prompt_name"] == "search_query", "Не применён prompt для запросов.")
    check.is_true(
        all(call["normalize_embeddings"] is True for call in model.calls),
        "Векторы должны нормализоваться.",
    )
    check.is_true(
        all(call["show_progress_bar"] is False for call in model.calls),
        "Отображение прогресса должно быть отключено.",
    )


def test_sentence_transformer_rejects_unsupported_dimensions() -> None:
    # Arrange
    unsupported_dimension = 1024

    # Act
    with pytest.raises(ValueError, match="32, 64, 128, 256"):
        LocalTransformerEmbeddings(dims=unsupported_dimension, batch_size=4)

    # Assert
    # pytest.raises проверяет тип и сообщение исключения.


def test_local_provider_defaults_to_user2_small_dimension() -> None:
    # Arrange
    local_provider = Providers.LOCAL
    remote_provider = Providers.OPENAI

    # Act
    local = EmbeddingConfig(provider=local_provider)
    remote = EmbeddingConfig(provider=remote_provider)

    # Assert
    check.is_true(
        local.dim == LOCAL_DEFAULT_DIMENSION,
        "USER2-small должна использовать собственную размерность по умолчанию.",
    )
    check.is_true(local.model == DEFAULT_MODEL, "Не выбрана модель USER2-small по умолчанию.")
    check.is_true(
        remote.dim == REMOTE_DEFAULT_DIMENSION,
        "Размерность OpenAI embeddings по умолчанию изменилась.",
    )


def test_collections_without_provider_default_to_local_cpu_model(tmp_path: Path) -> None:
    # Arrange
    raw_config = {"collections": [{"path": tmp_path}]}

    # Act
    config = EmbeddingConfig.model_validate(raw_config)

    # Assert
    check.is_true(
        config.provider == Providers.LOCAL,
        "Коллекции без провайдера должны выбирать локальный backend Sentence Transformers.",
    )
    check.is_true(config.dim == LOCAL_DEFAULT_DIMENSION, "USER2-small должна использовать размерность 384.")
    check.is_true(
        config.model == DEFAULT_MODEL,
        "Локальная модель USER2-small должна выбираться по умолчанию.",
    )


def test_collection_path_must_exist(tmp_path: Path) -> None:
    # Arrange
    missing_path = tmp_path / "missing"

    # Act
    with pytest.raises(ValueError, match="Каталог коллекции не найден"):
        CollectionConfig(path=missing_path)

    # Assert
    # pytest.raises проверяет тип и сообщение исключения.


def test_collection_path_must_be_directory(tmp_path: Path) -> None:
    # Arrange
    file_path = tmp_path / "document.txt"
    file_path.write_text("not a directory", encoding="utf-8")

    # Act
    with pytest.raises(ValueError, match="не является каталогом"):
        CollectionConfig(path=file_path)

    # Assert
    # pytest.raises проверяет тип и сообщение исключения.


def test_provider_remains_required_without_collections() -> None:
    # Arrange
    empty_config: dict[str, object] = {}

    # Act
    with pytest.raises(ValueError):
        EmbeddingConfig.model_validate(empty_config)

    # Assert
    # pytest.raises проверяет тип исключения.

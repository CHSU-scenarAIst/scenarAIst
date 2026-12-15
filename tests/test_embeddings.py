"""Тесты локального backend эмбеддингов Sentence Transformers."""

from __future__ import annotations

import sys
from types import ModuleType
from typing import TYPE_CHECKING, Any, ClassVar

import pytest

from src.agent.embeddings import DEFAULT_SENTENCE_TRANSFORMER_MODEL, SentenceTransformerEmbeddings
from src.agent.model import EmbeddingConfig, Providers
from src.agent.vec_db import CollectionConfig

if TYPE_CHECKING:
    from pathlib import Path

TEST_VECTOR_DIMENSION = 128
LOCAL_DEFAULT_DIMENSION = 384
REMOTE_DEFAULT_DIMENSION = 1024


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


class FakeBatch(list[list[float]]):
    def tolist(self) -> list[list[float]]:
        return [list(vector) for vector in self]


class FakeSentenceTransformer:
    instance: ClassVar[FakeSentenceTransformer | None] = None

    def __init__(self, model_name: str, *, device: str, truncate_dim: int) -> None:
        self.model_name = model_name
        self.device = device
        self.truncate_dim = truncate_dim
        self.calls: list[dict[str, object]] = []
        FakeSentenceTransformer.instance = self

    def get_sentence_embedding_dimension(self) -> int:
        return self.truncate_dim

    def encode(self, texts: list[str], **kwargs: Any) -> FakeBatch:
        self.calls.append(kwargs)
        return FakeBatch([[float(len(text))] * self.truncate_dim for text in texts])


def test_sentence_transformer_uses_cpu_and_retrieval_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    module = ModuleType("sentence_transformers")
    module.__dict__["SentenceTransformer"] = FakeSentenceTransformer
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)

    embeddings = SentenceTransformerEmbeddings(dimensions=TEST_VECTOR_DIMENSION, batch_size=8)
    document_vectors = embeddings.embed_documents(["doc"])
    query_vector = embeddings.embed_query("q")

    model = FakeSentenceTransformer.instance
    if model is None:
        raise AssertionError("Fake SentenceTransformer was not initialized.")

    check(model.model_name == DEFAULT_SENTENCE_TRANSFORMER_MODEL, "Unexpected model name.")
    check(model.device == "cpu", "The local model must run on CPU.")
    check(model.truncate_dim == TEST_VECTOR_DIMENSION, "The configured vector dimension was not applied.")
    check(document_vectors == [[3.0] * TEST_VECTOR_DIMENSION], "Unexpected document embedding.")
    check(query_vector == [1.0] * TEST_VECTOR_DIMENSION, "Unexpected query embedding.")
    check(model.calls[0]["prompt_name"] == "search_document", "Document prompt was not applied.")
    check(model.calls[1]["prompt_name"] == "search_query", "Query prompt was not applied.")
    check(all(call["normalize_embeddings"] is True for call in model.calls), "Vectors must be normalized.")
    check(
        all(call["show_progress_bar"] is False for call in model.calls),
        "Progress output must be disabled.",
    )


def test_sentence_transformer_rejects_unsupported_dimensions() -> None:
    with pytest.raises(ValueError, match="32, 64, 128, 256"):
        SentenceTransformerEmbeddings(dimensions=1024, batch_size=4)


def test_local_provider_defaults_to_user2_small_dimension() -> None:
    local = EmbeddingConfig(provider=Providers.SENTENCE_TRANSFORMERS)
    remote = EmbeddingConfig(provider=Providers.OPENAI)

    check(local.dim == LOCAL_DEFAULT_DIMENSION, "USER2-small must default to its native vector dimension.")
    check(local.resolved_model == DEFAULT_SENTENCE_TRANSFORMER_MODEL, "USER2-small default model is missing.")
    check(remote.dim == REMOTE_DEFAULT_DIMENSION, "The OpenAI embeddings default must remain unchanged.")


def test_collections_without_provider_default_to_local_cpu_model(tmp_path: Path) -> None:
    config = EmbeddingConfig.model_validate(
        {
            "collections": [{"path": tmp_path}],
        }
    )

    check(
        config.provider == Providers.SENTENCE_TRANSFORMERS,
        "Collections without a provider must select the local Sentence Transformers backend.",
    )
    check(config.dim == LOCAL_DEFAULT_DIMENSION, "USER2-small must use its native default dimension.")
    check(
        config.resolved_model == DEFAULT_SENTENCE_TRANSFORMER_MODEL,
        "The local USER2-small model must be selected by default.",
    )


def test_collection_path_must_exist(tmp_path: Path) -> None:
    missing_path = tmp_path / "missing"

    with pytest.raises(ValueError, match="Каталог коллекции не найден"):
        CollectionConfig(path=missing_path)


def test_collection_path_must_be_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "document.txt"
    file_path.write_text("not a directory", encoding="utf-8")

    with pytest.raises(ValueError, match="не является каталогом"):
        CollectionConfig(path=file_path)


def test_provider_remains_required_without_collections() -> None:
    with pytest.raises(ValueError):
        EmbeddingConfig.model_validate({})

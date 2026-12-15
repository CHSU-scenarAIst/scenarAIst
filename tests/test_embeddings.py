"""Тесты локального backend эмбеддингов Sentence Transformers."""

import sys
from types import ModuleType
from typing import ClassVar

import pytest

from src.agent.embeddings import (
    DEFAULT_SENTENCE_TRANSFORMER_MODEL,
    SentenceTransformerEmbeddings,
)
from src.agent.model import EmbeddingConfig, Providers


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

    def encode(
        self,
        texts: list[str],
        *,
        prompt_name: str,
        batch_size: int,
        normalize_embeddings: bool,
        show_progress_bar: bool,
        convert_to_numpy: bool,
    ) -> FakeBatch:
        self.calls.append(
            {
                "prompt_name": prompt_name,
                "batch_size": batch_size,
                "normalize_embeddings": normalize_embeddings,
                "show_progress_bar": show_progress_bar,
                "convert_to_numpy": convert_to_numpy,
            }
        )
        return FakeBatch([[float(len(text))] * self.truncate_dim for text in texts])


def test_sentence_transformer_uses_cpu_and_retrieval_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    module = ModuleType("sentence_transformers")
    setattr(module, "SentenceTransformer", FakeSentenceTransformer)
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)

    embeddings = SentenceTransformerEmbeddings(dimensions=128, batch_size=8)
    document_vectors = embeddings.embed_documents(["doc"])
    query_vector = embeddings.embed_query("q")

    model = FakeSentenceTransformer.instance
    if model is None:
        raise AssertionError("Fake SentenceTransformer was not initialized.")

    check(model.model_name == DEFAULT_SENTENCE_TRANSFORMER_MODEL, "Unexpected model name.")
    check(model.device == "cpu", "The local model must run on CPU.")
    check(model.truncate_dim == 128, "The configured vector dimension was not applied.")
    check(document_vectors == [[3.0] * 128], "Unexpected document embedding.")
    check(query_vector == [1.0] * 128, "Unexpected query embedding.")
    check(model.calls[0]["prompt_name"] == "search_document", "Document prompt was not applied.")
    check(model.calls[1]["prompt_name"] == "search_query", "Query prompt was not applied.")
    check(all(call["normalize_embeddings"] is True for call in model.calls), "Vectors must be normalized.")
    check(all(call["show_progress_bar"] is False for call in model.calls), "Progress output must be disabled.")


def test_sentence_transformer_rejects_unsupported_dimensions() -> None:
    with pytest.raises(ValueError, match="32, 64, 128, 256"):
        SentenceTransformerEmbeddings(dimensions=1024)


def test_local_provider_defaults_to_user2_small_dimension() -> None:
    local = EmbeddingConfig(provider=Providers.SENTENCE_TRANSFORMERS)
    remote = EmbeddingConfig(provider=Providers.OPENAI)

    check(local.dim == 384, "USER2-small must default to its native vector dimension.")
    check(local.resolved_model == DEFAULT_SENTENCE_TRANSFORMER_MODEL, "USER2-small default model is missing.")
    check(remote.dim == 1024, "The OpenAI embeddings default must remain unchanged.")



def test_collections_without_provider_default_to_local_cpu_model() -> None:
    config = EmbeddingConfig.model_validate(
        {
            "collections": [{"path": "./docs/instruct"}],
        }
    )

    check(
        config.provider == Providers.SENTENCE_TRANSFORMERS,
        "Collections without a provider must select the local Sentence Transformers backend.",
    )
    check(config.dim == 384, "USER2-small must use its native default dimension.")
    check(
        config.resolved_model == DEFAULT_SENTENCE_TRANSFORMER_MODEL,
        "The local USER2-small model must be selected by default.",
    )


def test_provider_remains_required_without_collections() -> None:
    with pytest.raises(ValueError):
        EmbeddingConfig.model_validate({})

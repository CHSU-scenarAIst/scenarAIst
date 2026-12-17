"""Regression tests for exposing configured vector collections to the agent."""

from pathlib import Path
from typing import Any, cast

import pytest

import src.agent.model as model_module
from src.agent.model import AgentModel, CompletionConfig, EmbeddingConfig, Providers
from src.agent.vec_db import CollectionConfig


class FakeVectorStoreBuilder:
    def __init__(
        self,
        embedding_id: str,
        path: Path,
        embeddings: Any,
        dim: int,
        on_progress: Any = None,
    ) -> None:
        self.retrievers: list[object] = []
        self.collections: list[CollectionConfig] = []

    def build(self, collections: list[CollectionConfig]) -> None:
        self.collections = collections
        self.retrievers = [object()]


def test_built_vector_store_is_exposed_to_the_agent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collections = [CollectionConfig(path=tmp_path)]
    created_stores: list[FakeVectorStoreBuilder] = []
    model = AgentModel.__new__(AgentModel)
    model.chat_cfg = CompletionConfig(provider=Providers.OPENAI)
    model.embed_cfg = EmbeddingConfig(provider=Providers.OPENAI, collections=collections)
    model.vector_store = None

    monkeypatch.setitem(
        model_module.CHAT_FACTORIES,
        Providers.OPENAI.value,
        lambda _: cast(Any, object()),
    )
    monkeypatch.setitem(
        model_module.EMBEDDING_FACTORIES,
        Providers.OPENAI.value,
        lambda _: cast(Any, object()),
    )

    def create_vector_store_builder(*args: Any, **kwargs: Any) -> FakeVectorStoreBuilder:
        store = FakeVectorStoreBuilder(*args, **kwargs)
        created_stores.append(store)
        return store

    monkeypatch.setattr(model_module, "VectorStoreBuilder", cast(Any, create_vector_store_builder))

    model.build()

    assert model.vector_store is created_stores[0]
    assert created_stores[0].collections == collections
    assert created_stores[0].retrievers

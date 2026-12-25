"""Тесты конфигурации эмбеддингов и коллекций."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from pytest_check import check

from app.agent.src.config import CollectionConfig, EmbeddingConfig, Providers

LOCAL_DEFAULT_DIMENSION = 384

if TYPE_CHECKING:
    from pathlib import Path


def test_embeddings_config_defaults_to_local_provider() -> None:
    # Arrange
    config = EmbeddingConfig()

    # Act
    provider = config.provider
    dimension = config.dim

    # Assert
    check.is_true(provider == Providers.LOCAL, "Провайдер эмбеддингов по умолчанию должен быть локальным.")
    check.is_true(
        dimension == LOCAL_DEFAULT_DIMENSION,
        "Размерность локальных эмбеддингов по умолчанию должна быть 384.",
    )


def test_collections_without_provider_default_to_local_provider(tmp_path: Path) -> None:
    # Arrange
    raw_config = {"collections": [{"path": tmp_path}]}

    # Act
    config = EmbeddingConfig.model_validate(raw_config)

    # Assert
    check.is_true(
        config.provider == Providers.LOCAL,
        "Коллекции без указанного провайдера должны использовать локальный backend.",
    )


def test_collection_path_must_exist(tmp_path: Path) -> None:
    # Arrange
    missing_path = tmp_path / "missing"

    # Act / Assert
    with pytest.raises(ValueError, match="Path does not point to a directory"):
        CollectionConfig(path=missing_path)


def test_collection_path_must_be_directory(tmp_path: Path) -> None:
    # Arrange
    file_path = tmp_path / "document.txt"
    file_path.write_text("not a directory", encoding="utf-8")

    # Act / Assert
    with pytest.raises(ValueError, match="Path does not point to a directory"):
        CollectionConfig(path=file_path)

"""Тесты разрешения путей приложения."""

from pathlib import Path
from typing import TYPE_CHECKING

from app.agent.src import core
from app.agent.tests.assertions import check

if TYPE_CHECKING:
    import pytest


def test_relative_paths_are_resolved_next_to_application(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setattr(core, "application_directory", lambda: tmp_path)
    relative_path = Path("qdrant")

    # Act
    resolved_path = core.resolve_application_path(relative_path)

    # Assert
    check(
        resolved_path == tmp_path / "qdrant",
        "Относительный путь должен разрешаться рядом с приложением.",
    )


def test_absolute_paths_are_preserved(tmp_path: Path) -> None:
    # Arrange
    absolute_path = tmp_path / "external-storage"

    # Act
    resolved_path = core.resolve_application_path(absolute_path)

    # Assert
    check(
        resolved_path == absolute_path,
        "Абсолютный путь должен оставаться без изменений.",
    )

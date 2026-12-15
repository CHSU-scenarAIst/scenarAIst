"""Тесты разрешения путей приложения."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import src.app_paths

if TYPE_CHECKING:
    import pytest


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def test_relative_paths_are_resolved_next_to_application(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(src.app_paths, "application_directory", lambda: tmp_path)

    check(
        src.app_paths.resolve_application_path(Path("qdrant")) == tmp_path / "qdrant",
        "Относительный путь должен разрешаться рядом с приложением.",
    )


def test_absolute_paths_are_preserved(tmp_path: Path) -> None:
    absolute_path = tmp_path / "external-storage"

    check(
        src.app_paths.resolve_application_path(absolute_path) == absolute_path,
        "Абсолютный путь должен оставаться без изменений.",
    )

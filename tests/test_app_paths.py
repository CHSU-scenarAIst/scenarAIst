"""Тесты разрешения путей приложения."""

from __future__ import annotations

from pathlib import Path

import pytest

import src.app_paths


def test_relative_paths_are_resolved_next_to_application(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(src.app_paths, "application_directory", lambda: tmp_path)

    assert src.app_paths.resolve_application_path(Path("qdrant")) == tmp_path / "qdrant"


def test_absolute_paths_are_preserved(tmp_path: Path) -> None:
    absolute_path = tmp_path / "external-storage"

    assert src.app_paths.resolve_application_path(absolute_path) == absolute_path

from __future__ import annotations

from typing import TYPE_CHECKING

import src.ui.handler
from src.ui.handler import HandlerBackend

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


class StubInvoker:
    def invoke(self, task: str, min_steps: int, add_instruct: str) -> str:
        return ""


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def test_save_replaces_file_atomically_and_keeps_backup(tmp_path: Path) -> None:
    target = tmp_path / "scenario.json"
    backend = HandlerBackend(invoker=StubInvoker(), write_response=False)

    backend.save("", str(target), '{"answer": "first"}')
    check(
        target.read_text(encoding="utf-8") == '{"answer": "first"}',
        "Первое сохранение не записало ожидаемое содержимое.",
    )
    check(not target.with_suffix(".json.bak").exists(), "При первой записи не должно быть резервной копии.")

    backend.save("", str(target), '{"answer": "second"}')

    check(
        target.read_text(encoding="utf-8") == '{"answer": "second"}',
        "Новое содержимое не заменило прежний файл.",
    )
    check(
        target.with_suffix(".json.bak").read_text(encoding="utf-8") == '{"answer": "first"}',
        "Предыдущее содержимое не сохранено в .bak.",
    )
    check(
        not list(tmp_path.glob("." + target.name + ".*.tmp")),
        "После сохранения остался временный файл.",
    )


def test_relative_response_directory_is_next_to_application(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(src.ui.handler, "application_directory", lambda: tmp_path)
    backend = HandlerBackend(invoker=StubInvoker(), write_response=False)

    backend.save("responses", "scenario-001", '{"answer": "saved"}')

    target = tmp_path / "responses" / "scenario-001.json"
    check(target.is_file(), "Ответ должен сохраняться в responses рядом с приложением.")
    check(
        target.read_text(encoding="utf-8") == '{"answer": "saved"}',
        "Сохранённый ответ содержит неожиданные данные.",
    )

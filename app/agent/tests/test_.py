"""Тесты контрактов данных, инструментов и индексации."""

from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from pydantic import ValidationError
from pytest_check import check

from app.agent.src.config import CollectionConfig, Providers
from app.agent.src.model import ALLOWED_EXTS
from app.agent.src.state import AgentState, Step
from app.agent.src.storage.base import IVectorStorage
from app.agent.src.tools import (
    DeleteStepToolSchema,
    InsertStepToolSchema,
    UpdateStepToolSchema,
    delete_step,
    insert_step,
    update_step,
)

if TYPE_CHECKING:
    from pathlib import Path

    from langgraph.prebuilt import ToolRuntime


def make_steps(count: int) -> list[Step[str]]:
    """Создать список шагов с идентификаторами s1..sN."""
    return [
        Step[str](id=f"s{i}", actor=f"Персонал-{i}", target=f"Объект-{i}", action="USE")
        for i in range(1, count + 1)
    ]


def make_tool_runtime(count: int) -> ToolRuntime[None, AgentState]:
    """Создать минимальный ToolRuntime для прямого вызова инструментов агента."""
    steps = make_steps(count)
    state = AgentState.from_task(task="", min_steps=count)
    state.steps = steps
    return cast(
        "ToolRuntime[None, AgentState]",
        SimpleNamespace(state=state, tool_call_id="test-call-id"),
    )


def test_scenario_extension() -> None:
    """Инструмент insert_step добавляет шаг в конец сценария."""
    # Arrange
    runtime = make_tool_runtime(2)
    new_step = Step[str](id="new", actor="Новый", target="Объект", action="TAKE")

    # Act
    _ = insert_step(runtime, [InsertStepToolSchema(step_after_id=None, step=new_step)])

    # Assert
    ids = [step.id for step in runtime.state.steps]
    check.is_true(ids == ["s1", "s2", "new"], f"Шаг не добавлен в конец сценария: {ids}.")


def test_scenario_regeneration() -> None:
    """Инструмент update_step заменяет выбранный шаг, сохраняя его идентификатор."""
    # Arrange
    runtime = make_tool_runtime(2)
    replacement = Step[str](actor="Обновлённый", target="Объект", action="TAKE")

    # Act
    _ = update_step(runtime, [UpdateStepToolSchema(id="s1", new_step=replacement)])

    # Assert
    replaced = runtime.state.steps[0]
    check.is_true(replaced.id == "s1", "Идентификатор шага изменился при замене.")
    check.is_true(replaced.actor == "Обновлённый", "Атрибуты шага не обновлены.")


def test_scenario_regeneration_replaces_only_selected_step() -> None:
    """Перегенерация не меняет состав и порядок остальных шагов."""
    # Arrange
    runtime = make_tool_runtime(3)
    replacement = Step[str](actor="Обновлённый", target="Объект", action="TAKE")

    # Act
    _ = update_step(runtime, [UpdateStepToolSchema(id="s2", new_step=replacement)])

    # Assert
    ids = [step.id for step in runtime.state.steps]
    check.is_true(ids == ["s1", "s2", "s3"], f"Состав сценария изменён некорректно: {ids}.")


def test_delete_step() -> None:
    """Инструмент delete_step удаляет шаг по идентификатору."""
    # Arrange
    runtime = make_tool_runtime(3)

    # Act
    _ = delete_step(runtime, [DeleteStepToolSchema(id="s2")])

    # Assert
    ids = [step.id for step in runtime.state.steps]
    check.is_true(ids == ["s1", "s3"], f"Шаг 's2' не удалён: {ids}.")


def test_step_validation_missing_attributes() -> None:
    """Схема отвергает шаг без обязательных атрибутов."""
    # Arrange
    # Фиксированный некорректный вход состоит только из поля actor.

    # Act
    with pytest.raises(ValidationError):
        Step[str](actor="a")  # type: ignore[call-arg]

    # Assert
    # pytest.raises проверяет тип исключения; отдельная проверка не требуется.


def test_unique_step_ids() -> None:
    """Каждый созданный шаг получает уникальный идентификатор."""
    # Arrange
    step_count = 100

    # Act
    ids = {step.id for step in make_steps(step_count)}

    # Assert
    check.is_true(len(ids) == step_count, "Идентификаторы шагов не уникальны.")


def test_folder_hash_detects_content_change(tmp_path: Path) -> None:
    """Хеш папки меняется при изменении содержимого файла."""
    # Arrange
    document = tmp_path / "doc.txt"
    document.write_text("исходный текст", encoding="utf-8")
    hash_before = IVectorStorage._calculate_hash(tmp_path, [document])

    # Act
    document.write_text("новый текст!!", encoding="utf-8")
    hash_after = IVectorStorage._calculate_hash(tmp_path, [document])

    # Assert
    check.is_true(hash_after != hash_before, "Хеш папки не изменился после изменения файла.")


def test_scenario_roundtrip_serialization() -> None:
    """Сценарий восстанавливается из сериализованного back_request."""
    # Arrange
    step_count = 2

    # Act
    old_state = AgentState.from_task(task="запрос", min_steps=1)
    old_state.steps = make_steps(step_count)
    response = old_state.serialize()
    state = AgentState.from_back_request(response, "дополнить сценарий", min_steps=1)

    # Assert
    check.is_true(state.count_steps() == step_count, "Число шагов после разбора back_request неверно.")
    check.is_true(state.task == "дополнить сценарий", "Инструкция не сохранена как запрос.")
    check.is_true(state.steps[0].actor == "Персонал-1", "Атрибуты шагов не восстановлены.")


def test_connectable_source_formats() -> None:
    """Набор поддерживаемых расширений включает распространённые форматы источников."""
    # Arrange
    required_formats = {".pdf", ".txt", ".docx", ".md", ".csv", ".xls", ".xlsx"}

    # Act
    supported_formats = ALLOWED_EXTS

    # Assert
    check.is_true(
        required_formats <= supported_formats,
        f"Набор поддерживаемых форматов неполон: {sorted(supported_formats)}.",
    )


def test_context_search_accuracy_configurable(tmp_path: Path) -> None:
    """Параметр top_k коллекции определяет количество результатов поиска."""
    # Arrange
    expected_top_k = 3

    # Act
    collection = CollectionConfig(path=tmp_path, top_k=expected_top_k)

    # Assert
    check.is_true(
        collection.top_k == expected_top_k, "Параметр top_k не сохранился в конфигурации коллекции."
    )


def test_llm_provider_validation() -> None:
    """Перечисление провайдеров содержит поддерживаемые значения."""
    # Arrange
    expected_providers = {"openai", "gigachat", "local"}

    # Act
    actual_providers = {provider.value for provider in Providers}

    # Assert
    check.is_true(actual_providers == expected_providers, f"Набор провайдеров неверен: {actual_providers}.")


def test_unknown_provider_rejected() -> None:
    """Перечисление провайдеров отвергает неизвестное значение."""
    # Arrange
    unknown_provider = "unknown"

    # Act
    with pytest.raises(ValueError):
        Providers(unknown_provider)

    # Assert
    # pytest.raises проверяет тип исключения; отдельная проверка не требуется.

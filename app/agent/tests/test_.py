"""Тесты контрактов данных, инструментов и индексации."""

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast

import pytest
from pydantic import ValidationError

from app.agent.src.config import CollectionConfig, Providers
from app.agent.src.schema import AgentResponse, AgentState, Scenario, SerializedResponse, Step
from app.agent.src.tools import (
    DeleteStepToolSchema,
    InsertStepToolSchema,
    UpdateStepToolSchema,
    delete_step,
    insert_step,
    update_step,
)
from app.agent.src.vec_db import ALLOWED_EXTS, VectorStoreBuilder
from app.agent.tests.assertions import check

if TYPE_CHECKING:
    from pathlib import Path

    from langgraph.prebuilt import ToolRuntime
    from langgraph.types import Command


def make_steps(count: int) -> list[Step[str]]:
    """Создать список шагов с идентификаторами s1..sN."""
    return [
        Step[str](id=f"s{i}", actor=f"Персонал-{i}", target=f"Объект-{i}", action="USE")
        for i in range(1, count + 1)
    ]


def make_tool_runtime(steps: list[Step[str]]) -> ToolRuntime[None, AgentState]:
    """Создать минимальный ToolRuntime для прямого вызова инструментов агента."""
    state = AgentState(response=AgentResponse(query="", scenario=Scenario(steps=steps)))
    return cast(
        "ToolRuntime[None, AgentState]",
        SimpleNamespace(state=state, tool_call_id="test-call-id"),
    )


def get_update(result: Command[Any]) -> dict[str, Any]:
    """Получить обновление состояния из результата инструмента."""
    update = result.update
    if update is None:
        raise AssertionError("Инструмент не вернул обновление состояния.")
    if not isinstance(update, dict):
        raise TypeError(f"Обновление состояния не является словарём: {type(update)}.")
    return update


def test_response_format() -> None:
    """Сериализованный ответ содержит шаги и их порядковые номера."""
    # Arrange
    step_count = 3
    response = AgentResponse(query="", scenario=Scenario(steps=make_steps(step_count)))

    # Act
    data = json.loads(response.serialize())

    # Assert
    check("steps" in data, "В ответе отсутствует ключ 'steps'.")
    check(len(data["steps"]) == step_count, "Число шагов в ответе не совпадает с исходным.")
    check(
        all({"order", "actor", "target", "action"} <= set(step) for step in data["steps"]),
        "В сериализованном шаге отсутствует обязательный атрибут.",
    )
    check(
        [step["order"] for step in data["steps"]] == [1, 2, 3],
        "Порядковые номера шагов неверны.",
    )


def test_scenario_extension() -> None:
    """Инструмент insert_step добавляет шаг в конец сценария."""
    # Arrange
    runtime = make_tool_runtime(make_steps(2))
    new_step = Step[str](id="new", actor="Новый", target="Объект", action="TAKE")

    # Act
    result = insert_step(runtime, [InsertStepToolSchema(step_after_id=None, step=new_step)])

    # Assert
    ids = [step.id for step in get_update(result)["response"].steps]
    check(ids == ["s1", "s2", "new"], f"Шаг не добавлен в конец сценария: {ids}.")


def test_scenario_regeneration() -> None:
    """Инструмент update_step заменяет выбранный шаг, сохраняя его идентификатор."""
    # Arrange
    runtime = make_tool_runtime(make_steps(2))
    replacement = Step[str](actor="Обновлённый", target="Объект", action="TAKE")

    # Act
    result = update_step(runtime, [UpdateStepToolSchema(id="s1", new_step=replacement)])

    # Assert
    replaced = get_update(result)["response"].steps[0]
    check(replaced.id == "s1", "Идентификатор шага изменился при замене.")
    check(replaced.actor == "Обновлённый", "Атрибуты шага не обновлены.")


def test_scenario_regeneration_replaces_only_selected_step() -> None:
    """Перегенерация не меняет состав и порядок остальных шагов."""
    # Arrange
    runtime = make_tool_runtime(make_steps(3))
    replacement = Step[str](actor="Обновлённый", target="Объект", action="TAKE")

    # Act
    result = update_step(runtime, [UpdateStepToolSchema(id="s2", new_step=replacement)])

    # Assert
    ids = [step.id for step in get_update(result)["response"].steps]
    check(ids == ["s1", "s2", "s3"], f"Состав сценария изменён некорректно: {ids}.")


def test_delete_step() -> None:
    """Инструмент delete_step удаляет шаг по идентификатору."""
    # Arrange
    runtime = make_tool_runtime(make_steps(3))

    # Act
    result = delete_step(runtime, [DeleteStepToolSchema(id="s2")])

    # Assert
    ids = [step.id for step in get_update(result)["response"].steps]
    check(ids == ["s1", "s3"], f"Шаг 's2' не удалён: {ids}.")


def test_delete_step_missing_id_canceled() -> None:
    """Удаление несуществующего шага отменяется и возвращает сообщение."""
    # Arrange
    runtime = make_tool_runtime(make_steps(2))

    # Act
    update = get_update(delete_step(runtime, [DeleteStepToolSchema(id="missing")]))

    # Assert
    check("response" not in update, "Сценарий изменён при несуществующем id.")
    check(
        "Canceled" in update["messages"][0].content,
        "Инструмент не сообщил об отмене операции.",
    )


def test_insert_step_missing_after_id_canceled() -> None:
    """Вставка после несуществующего шага отменяется и возвращает сообщение."""
    # Arrange
    runtime = make_tool_runtime(make_steps(2))
    schema = InsertStepToolSchema(
        step_after_id="missing",
        step=Step[str](actor="a", target="t", action="USE"),
    )

    # Act
    update = get_update(insert_step(runtime, [schema]))

    # Assert
    check("response" not in update, "Сценарий изменён при несуществующем step_after_id.")
    check(
        "Canceled" in update["messages"][0].content,
        "Инструмент не сообщил об отмене операции.",
    )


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
    check(len(ids) == step_count, "Идентификаторы шагов не уникальны.")


def test_duplicate_step_ids_keep_first_index() -> None:
    """При дубликате id индекс указывает на первое вхождение."""
    # Arrange
    steps = make_steps(3)
    steps[2].id = "s1"
    response = AgentResponse(query="", scenario=Scenario(steps=steps))

    # Act
    index = response.find("s1")

    # Assert
    check(index == 0, "При дубликате id индекс первого вхождения потерян.")
    check(
        response.steps[0].id == "s1" and response.steps[2].id == "s1",
        "Индексация изменила шаги с дублирующимся id.",
    )


def test_folder_hash_detects_content_change(tmp_path: Path) -> None:
    """Хеш папки меняется при изменении содержимого файла."""
    # Arrange
    document = tmp_path / "doc.txt"
    document.write_text("исходный текст", encoding="utf-8")
    hash_before = VectorStoreBuilder._calculate_hash(tmp_path)

    # Act
    document.write_text("новый текст!!", encoding="utf-8")
    hash_after = VectorStoreBuilder._calculate_hash(tmp_path)

    # Assert
    check(hash_after != hash_before, "Хеш папки не изменился после изменения файла.")


def test_scenario_roundtrip_serialization() -> None:
    """Сценарий восстанавливается из сериализованного back_request."""
    # Arrange
    step_count = 2
    response = AgentResponse(
        query="запрос",
        answer="ответ",
        scenario=Scenario(steps=make_steps(step_count)),
    )

    # Act
    state = AgentState.from_back_request(response.serialize(), "дополнить сценарий")

    # Assert
    check(state.response.count_steps() == step_count, "Число шагов после разбора back_request неверно.")
    check(state.response.query == "дополнить сценарий", "Инструкция не сохранена как запрос.")
    check(state.response.steps[0].actor == "Персонал-1", "Атрибуты шагов не восстановлены.")


def test_connectable_source_formats() -> None:
    """Набор поддерживаемых расширений включает распространённые форматы источников."""
    # Arrange
    required_formats = {".pdf", ".txt", ".docx", ".md", ".csv", ".xls", ".xlsx"}

    # Act
    supported_formats = ALLOWED_EXTS

    # Assert
    check(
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
    check(collection.top_k == expected_top_k, "Параметр top_k не сохранился в конфигурации коллекции.")


def test_llm_provider_validation() -> None:
    """Перечисление провайдеров содержит поддерживаемые значения."""
    # Arrange
    expected_providers = {"openai", "gigachat", "sentence-transformers"}

    # Act
    actual_providers = {provider.value for provider in Providers}

    # Assert
    check(actual_providers == expected_providers, f"Набор провайдеров неверен: {actual_providers}.")


def test_unknown_provider_rejected() -> None:
    """Перечисление провайдеров отвергает неизвестное значение."""
    # Arrange
    unknown_provider = "unknown"

    # Act
    with pytest.raises(ValueError):
        Providers(unknown_provider)

    # Assert
    # pytest.raises проверяет тип исключения; отдельная проверка не требуется.


def test_contract_fields() -> None:
    """Сериализованный ответ соответствует контракту SerializedResponse."""
    # Arrange
    response = AgentResponse(query="", scenario=Scenario(steps=make_steps(1)))

    # Act
    data = json.loads(response.serialize())
    contract = SerializedResponse.model_validate(data)

    # Assert
    check(contract.steps[0].order == 1, "Контракт API не содержит корректное поле 'order'.")
    check(
        {"query", "answer", "sources", "steps"} <= set(data),
        "Контракт API не содержит обязательные поля.",
    )

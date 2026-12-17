"""Инструменты для редактирования Сценария.
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

__all__ = ["AgentResponse", "AgentState"]

import logging
from enum import StrEnum
from typing import Any

from langchain.messages import ToolMessage
from langchain.tools import BaseTool, tool

# ToolRuntime must remain a runtime import for LangGraph tool argument injection.
from langgraph.prebuilt import ToolRuntime  # noqa: TC002
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.agent.src.schema import AgentResponse, AgentState, Step

LOGGER = logging.getLogger(__name__)


class AgentToolsBuilder:
    """Сборщик инструментов для ИИ-Сценариста."""

    def build(self, actions: dict[str, str]) -> list[BaseTool]:
        """Собрать инструменты агента."""

        ActionT = StrEnum("Action", actions)  # type: ignore[misc]  # noqa: N806
        DynamicStep = Step[ActionT]  # noqa: N806

        insert_step_tool = tool(name_or_callable=insert_step, args_schema=InsertStepsToolSchema[DynamicStep])
        update_step_tool = tool(name_or_callable=update_step, args_schema=UpdateStepsToolSchema[DynamicStep])

        return [
            tool(get_scenario),
            tool(delete_step),
            insert_step_tool,
            update_step_tool,
        ]


# ! [AI Note] Секция не_добавлять_в / удалить_из документации


class DeleteStepToolSchema(BaseModel):
    id: str = Field(description="ID шага, который нужно удалить.")


class InsertStepToolSchema[StepT: Step[Any]](BaseModel):
    step_after_id: str | None = Field(
        default=None,
        description="ID шага, после которого нужно вставить Шаг, или None для вставки в конец.",
    )
    step: StepT = Field(description="Новый Шаг для вставки.")


class InsertStepsToolSchema[StepT: Step[Any]](BaseModel):
    steps: list[InsertStepToolSchema[StepT]] = Field(description="Список шагов для вставки.")


class UpdateStepToolSchema[StepT: Step[Any]](BaseModel):
    id: str = Field(description="ID шага, который нужно обновить.")
    new_step: StepT = Field(description="Обновлённый Шаг.")


class UpdateStepsToolSchema[StepT: Step[Any]](BaseModel):
    steps: list[UpdateStepToolSchema[StepT]] = Field(description="Список шагов для обновления.")


LOG_PATTERN = "[%s] -- %s"


def get_scenario(rtm: ToolRuntime[None, AgentState]) -> Command[Any]:
    """Получить текущее актуальное состояние Сценария с порядковыми номерами шагов."""

    response = rtm.state.response.model_copy(deep=True)
    steps = response.serialize()
    mes = f"Current Scenario steps: {steps}."
    LOGGER.debug(LOG_PATTERN, "get_scenario", mes)
    tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
    return Command(
        update={
            "messages": [tool_mes],
        }
    )


def delete_step(rtm: ToolRuntime[None, AgentState], steps: list[DeleteStepToolSchema]) -> Command[Any]:
    """Удалить Шаги из Сценария по их ids."""

    response = rtm.state.response.model_copy(deep=True)
    missing = [ds for ds in steps if response.find(ds.id) is None]
    if missing:
        mes = f"Not found: {[i.id for i in missing]} steps.id. Canceled."
        LOGGER.warning(LOG_PATTERN, "delete_step", mes)
        tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
        return Command(
            update={
                "messages": [tool_mes],
            }
        )

    ids_to_delete = {ds.id for ds in steps}
    response.steps = [s for s in response.steps if s.id not in ids_to_delete]
    response._rebuild_indexes()

    mes = f"Deleted: {len(steps)}."
    LOGGER.info(LOG_PATTERN, "delete_step", mes)
    tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
    return Command(
        update={
            "response": response,
            "messages": [tool_mes],
        }
    )


def insert_step(
    rtm: ToolRuntime[None, AgentState], steps: list[InsertStepToolSchema[Step[str]]]
) -> Command[Any]:
    "Добавить Шаги в Сценарий после указанных id Шагов."

    scenario = rtm.state.response.model_copy(deep=True)
    inserts: list[tuple[str | None, int, Step[str]]] = []

    for s in steps:
        step_obj = Step[str](**s.step.model_dump())

        if not s.step_after_id:
            inserts.append((None, len(scenario.steps), step_obj))
            continue

        if (idx := scenario.find(s.step_after_id)) is not None:
            inserts.append((s.step_after_id, idx, step_obj))
            continue

        mes = f"Warning: step '{s.step_after_id}' not found or '{step_obj} is not Step'. Canceled."
        LOGGER.warning(LOG_PATTERN, "insert_step", mes)
        tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
        return Command(
            update={
                "messages": [tool_mes],
            }
        )

    indexed: list[tuple[int, int, Step[str]]] = []
    for order, (after_id, idx, step) in enumerate(inserts):
        target_idx = scenario.count_steps() if after_id is None else idx + 1
        indexed.append((target_idx, order, step))

    add_steps = scenario.steps.copy()
    for tidx, _, step in sorted(indexed, key=lambda x: (x[0], x[1]), reverse=True):
        add_steps.insert(tidx, step)
    scenario.steps = add_steps

    mes = f"Inserted: {len(inserts)}"
    LOGGER.info(LOG_PATTERN, "insert_step", mes)
    tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
    return Command(
        update={
            "response": scenario,
            "messages": [tool_mes],
        }
    )


def update_step(
    rtm: ToolRuntime[None, AgentState], steps: list[UpdateStepToolSchema[Step[str]]]
) -> Command[Any]:
    "Изменить существующие Шаги Сценария."

    response = rtm.state.response.model_copy(deep=True)
    parsed: list[tuple[int, Step[str]]] = []
    for s in steps:
        index = response.find(s.id)
        if index is None:
            mes = f"Updated: {0}, '{s.id}' not found. Canceled."
            LOGGER.warning(LOG_PATTERN, "update_step", mes)
            tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
            return Command(
                update={
                    "messages": [tool_mes],
                }
            )

        step_obj = Step[str](id=s.id, **s.new_step.model_dump(exclude={"id"}))
        parsed.append((index, step_obj))

    for index, step in parsed:
        response.steps[index] = step

    mes = f"Updated: {len(parsed)}."
    LOGGER.info(LOG_PATTERN, "update_step", mes)
    tool_mes = ToolMessage(content=mes, tool_call_id=rtm.tool_call_id)
    return Command(
        update={
            "response": response,
            "messages": [tool_mes],
        }
    )

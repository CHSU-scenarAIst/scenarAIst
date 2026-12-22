"""Структура Сценария и схемы ответа агента-Сценариста.
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

import operator
import uuid
from typing import Annotated, Any, Self

from langchain.messages import AnyMessage  # noqa: TC002 # AnyMessage must remain a runtime import.
from langgraph.graph import add_messages
from langgraph.managed import RemainingSteps  # noqa: TC002 # Pydantic and LangGraph resolve this at runtime.
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator


class AgentState(BaseModel):
    """СостояниеАгента. База данных состояния модели ИИ."""

    messages: Annotated[list[AnyMessage], add_messages] = Field(
        default_factory=list,
        description="История общения с моделью ИИ.",
    )
    task: str = Field(description="Исходный запрос к модели ИИ.")
    answer: str = Field(description="Сообщение от модели ИИ.")
    steps: list[Step[str]] = Field(default_factory=list, description="Массив Шагов Сценария.")
    sources: dict[int, dict[str, str]] = Field(default_factory=dict, description="Источники данных.")
    min_steps: int = Field(description="Минимальное число шагов в Сценарии.")
    invokes_count: Annotated[int, operator.add] = Field(default=0, description="Число вызовов модели ИИ.")
    # ! [AI Note] Не_добавлять_в / удалить_из документации `remaining_steps`
    remaining_steps: RemainingSteps = Field(default=25, description="Максимальное число вызовов модели ИИ.")
    model_config = ConfigDict(validate_assignment=True, validate_default=True)

    @classmethod
    def from_back_request(cls, task: str, instruct: str, min_steps: int) -> Self:
        """Создать из существующего Сценария."""
        raw = AgentResponse.model_validate_json(task)
        steps = [Step[str].model_validate(s.model_dump(exclude={"order"})) for s in raw.steps]
        return cls(
            task=task,
            answer="Передан пустой Сценарий." if not steps else "",
            steps=steps,
            min_steps=min_steps,
        )

    @classmethod
    def from_task(cls, task: str, min_steps: int) -> Self:
        """Создать из параметров генерации."""
        return cls(task=task, answer="", min_steps=min_steps)

    def find(self, id: str) -> int | None:
        """Вернуть индекс Шага в списке по его ID."""
        return self._steps_indexes.get(id)

    def count_steps(self) -> int:
        """Вернуть число Шагов в Сценарии."""
        return len(self._steps_indexes)

    def serialize(self) -> str:
        """Вернуть Сценарий с порядковыми номерами Шагов."""
        steps = [
            AgentResponseStep(**s.model_dump(), order=i)
            for i, s in enumerate(
                self.steps,
                start=1,
            )
        ]
        return AgentResponse(
            task=self.task,
            answer=self.answer,
            sources=self.sources,
            steps=steps,
        ).model_dump_json(indent=2)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    @field_validator("min_steps")
    @classmethod
    def _validate_min_steps(cls, min_steps: int) -> int:
        return max(0, min_steps)

    _steps_indexes: dict[str, int] = PrivateAttr(default_factory=dict)

    def model_post_init(self, _context: Any) -> None:
        self._rebuild_steps_indexes()

    def __setattr__(self, name: str, value: Any) -> None:
        super().__setattr__(name, value)
        if name == "steps":
            self._rebuild_steps_indexes()

    def _rebuild_steps_indexes(self) -> None:
        self._steps_indexes = {step.id: i for i, step in enumerate(self.steps) if step.id}


class Step[ActionT: str](BaseModel):
    """ШагСценария. Атомарная единица Сценария."""

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Уникальный идентификатор шага.",
    )
    actor: str = Field(description="Название/UID персонала.")
    target: str = Field(description="Название/UID составной части целевого объекта.")
    # ! [AI Note] В документации тип `ActionT` заменяется на `str`.
    action: ActionT = Field(description="Стандартное поведение сотрудника над целевым объектом.")
    # ? предусловие
    # ? постусловие


class AgentResponse(BaseModel):
    """Сценарий. Структура итогового Сценария."""

    task: str
    answer: str
    sources: dict[int, dict[str, str]]
    steps: list[AgentResponseStep]


class AgentResponseStep(Step[str]):
    """Шаг для контракта API с явным полем order."""

    order: int

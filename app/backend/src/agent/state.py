"""Структура Сценария и схемы ответа модели ИИ."""

import json
import operator
import uuid
from typing import Annotated, Any

from langchain.messages import AnyMessage  # noqa: TC002 # AnyMessage must remain a runtime import.
from langgraph.graph import add_messages
from langgraph.managed import RemainingSteps  # noqa: TC002
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, TypeAdapter, field_validator


class AgentState(BaseModel):
    """СостояниеАгента. База данных состояния модели ИИ."""

    messages: Annotated[list[AnyMessage], add_messages] = Field(default_factory=list)
    """История общения с моделью ИИ."""

    task: str
    """Исходный запрос к модели ИИ."""

    answer: str
    """Сообщение от модели ИИ."""

    steps: list[Step[str]] = []
    """Массив Шагов Сценария."""

    sources: dict[int, dict[str, str]] = {}
    """Источники данных."""

    min_steps: int
    """Минимальное число шагов в Сценарии."""

    invokes_count: Annotated[int, operator.add] = 0
    """Число вызовов модели ИИ."""

    @classmethod
    def from_back_request(cls, task: str, instruct: str, min_steps: int) -> AgentState:
        """Создать из существующего Сценария."""
        raw = TypeAdapter(dict[str, Any]).validate_json(task)
        raw.update(
            task=instruct,
            answer="Передан пустой Сценарий." if not raw.get("steps") else "",
            min_steps=min_steps,
        )
        return cls.model_validate(raw)

    @classmethod
    def from_task(cls, task: str, min_steps: int) -> AgentState:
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
        """Сценарий. Структура итогового Сценария."""
        data = self.model_dump(
            mode="json",
            include={"task", "answer", "sources"},
        )
        data["steps"] = [
            step.model_dump(mode="json") | {"order": i} for i, step in enumerate(self.steps, start=1)
        ]
        return json.dumps(data, ensure_ascii=False, indent=2)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации
    model_config = ConfigDict(validate_assignment=True, validate_default=True)

    remaining_steps: RemainingSteps = 25
    """Максимальное число вызовов модели ИИ."""

    @field_validator("min_steps")
    @classmethod
    def _validate_min_steps(cls, min_steps: int) -> int:
        return max(0, min_steps)

    _steps_indexes: dict[str, int] = PrivateAttr(default_factory=dict)

    def model_post_init(self, _context: Any) -> None:
        self.__rebuild_steps_indexes()

    def __setattr__(self, name: str, value: Any) -> None:
        super().__setattr__(name, value)
        if name == "steps":
            self.__rebuild_steps_indexes()

    def __rebuild_steps_indexes(self) -> None:
        self._steps_indexes = {step.id: i for i, step in enumerate(self.steps) if step.id}


class Step[ActionT: str](BaseModel):
    """ШагСценария. Атомарная единица Сценария."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    """Уникальный идентификатор Шага."""

    actor: str
    """Название/UID персонала."""

    target: str
    """Название/UID составной части целевого объекта."""

    # ! [AI Note] В документации тип `ActionT` заменяется на `str`.
    action: ActionT
    """Стандартное поведение сотрудника над целевым объектом."""

    # ? предусловие
    # ? постусловие

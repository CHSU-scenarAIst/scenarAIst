"""Схемы общения между пользовательским интерфейсом и моделью ИИ."""

from typing import Literal

from pydantic import BaseModel


class CreateScenarioRequest(BaseModel):
    """Параметры генерации Сценария."""

    task: str
    """Исходный запрос к модели ИИ."""

    min_steps: int = -1
    """Минимальное число шагов в Сценарии."""

    instruct: str = ""
    """Дополнительные инструкции генерации."""


# TODO зачем он?
class ProgressEvent(BaseModel):
    """Событие статуса инициализации бэкенда (SSE)."""

    status: Literal["idle", "starting", "ready", "failed"]
    """Текущий статус backend."""

    message: str
    """Сообщение для отображения клиенту."""

    error: str | None = None
    """Текст ошибки при status=failed."""

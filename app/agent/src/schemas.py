"""Pydantic-схемы для REST API."""

from pydantic import BaseModel, Field, field_validator


class ReadScenarioRequest(BaseModel):
    """Путь к ранее сохранённому JSON-сценарию."""

    path: str = Field(min_length=1, description="Путь к JSON-файлу относительно каталога приложения.")


class GenerateScenarioRequest(BaseModel):
    """Параметры генерации сценария."""

    task: str = Field(min_length=1, description="Задача для агента.")
    min_steps: int = Field(default=-1, description="Минимальное число шагов.")
    instruct: str = Field(default="", description="Дополнительная инструкция.")

    @field_validator("task")
    @classmethod
    def validate_task(cls, value: str) -> str:
        """Отклонить пустую задачу после обрезки пробелов."""
        task = value.strip()
        if not task:
            raise ValueError("Задача не может быть пустой.")
        return task


class ProgressEvent(BaseModel):
    """Событие прогресса инициализации бэкенда (SSE)."""

    status: str = Field(description="Статус: idle / starting / ready / failed.")
    stage: str = Field(description="Текущий этап инициализации.")
    message: str = Field(description="Человекочитаемое сообщение.")
    current: int = Field(default=0, description="Текущий шаг.")
    total: int = Field(default=0, description="Общее число шагов.")
    error: str | None = Field(default=None, description="Текст ошибки (при status=failed).")

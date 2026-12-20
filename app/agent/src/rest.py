"""Ручки бэкенда.
[Ai Note] Не добавляй в документацию этот модуль.
"""

import asyncio
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from app.agent.src.deps import AgentDep, RunnerDep


BACKEND = APIRouter(prefix="/backend", tags=["backend"])


@BACKEND.get("/health")
async def health(runner: RunnerDep) -> dict[str, object]:
    """Статус инициализации бэкенда."""
    return runner._current


@BACKEND.post("/retry")
async def retry_backend(
    runner: RunnerDep,
    request: Request,
) -> dict[str, object]:
    """Повторить инициализацию после предыдущей ошибки."""
    return runner.start(request.app)


@BACKEND.get("/events")
async def backend_events(
    request: Request,
    runner: RunnerDep,
) -> StreamingResponse:
    """SSE-поток прогресса инициализации бэкенда."""
    subscriber = runner.subscribe()

    async def _events() -> AsyncGenerator[str]:
        try:
            while not await request.is_disconnected():
                try:
                    payload = await asyncio.wait_for(subscriber.get(), timeout=15)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                else:
                    yield f"data: {payload}\n\n"
        finally:
            runner.unsubscribe(subscriber)

    return StreamingResponse(
        _events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


SCENARIOS = APIRouter(prefix="/scenarios", tags=["scenarios"])


@SCENARIOS.post("/generate")
async def generate_scenario(
    request: CreateScenarioRequest,
    agent: AgentDep,
) -> str:
    """Сгенерировать новый сценарий через агента."""
    return agent.invoke(
        task=request.task.strip(),
        min_steps=request.min_steps,
        instruct=request.instruct,
    )


class CreateScenarioRequest(BaseModel):
    """Параметры генерации Сценария."""

    task: str = Field(min_length=1, description="Задача для генерации.")
    min_steps: int = Field(default=-1, description="Минимальное число шагов в Сценарии.")
    instruct: str = Field(default="", description="Дополнительные инструкции генерации.")

    @field_validator("task")
    @classmethod
    def validate_task(cls, value: str) -> str:
        """Отклонить пустую задачу после обрезки пробелов."""
        task = value.strip()
        if not task:
            raise ValueError("Задача не может быть пустой.")
        return task


class ProgressEvent(BaseModel):
    """TODO Событие прогресса инициализации бэкенда (SSE)."""

    status: str = Field(description="Статус: idle / starting / ready / failed.")
    stage: str = Field(description="Текущий этап инициализации.")
    message: str = Field(description="Человекочитаемое сообщение.")
    current: int = Field(default=0, description="Текущий шаг.")
    total: int = Field(default=0, description="Общее число шагов.")
    error: str | None = Field(default=None, description="Текст ошибки (при status=failed).")

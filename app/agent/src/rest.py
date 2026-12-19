"""REST-маршруты бэкенда."""

import asyncio
import logging
from typing import TYPE_CHECKING, Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse, StreamingResponse

from app.agent.src.runner import AgentRunner

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from app.agent.src.deps import AgentDep
    from app.agent.src.schemas import GenerateScenarioRequest, ReadScenarioRequest

LOGGER = logging.getLogger(__name__)


def _get_runner(request: Request) -> AgentRunner:
    return request.app.state.runner  # type: ignore[no-any-return]


RunnerDep = Annotated[AgentRunner, Depends(_get_runner)]


# ==================== /api/backend — здоровье, SSE, повторный запуск ====================

BACKEND = APIRouter(prefix="/backend", tags=["backend"])


@BACKEND.get("/health")
async def health(runner: RunnerDep) -> dict[str, object]:
    """Статус инициализации бэкенда."""
    return runner._current


@BACKEND.post("/retry")
async def retry_backend(runner: RunnerDep, request: Request) -> dict[str, object]:
    """Повторить инициализацию после предыдущей ошибки."""
    return runner.start(request.app)


@BACKEND.get("/events")
async def backend_events(
    request: Request,
    runner: RunnerDep,
) -> StreamingResponse:
    """SSE-поток прогресса инициализации бэкенда."""
    subscriber = runner.subscribe()

    async def _events() -> AsyncIterator[str]:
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


# ==================== /api/scenarios — генерация и чтение ====================

SCENARIOS = APIRouter(prefix="/scenarios", tags=["scenarios"])


@SCENARIOS.post("/generate")
async def generate_scenario(
    request: GenerateScenarioRequest,
    agent: AgentDep,
) -> str:
    """Сгенерировать новый сценарий через агента."""
    return agent.invoke(
        task=request.task.strip(),
        min_steps=request.min_steps,
        instruct=request.instruct,
    )


@SCENARIOS.post("/read", response_class=PlainTextResponse)
async def read_scenario(
    request: ReadScenarioRequest,
) -> str:
    """Прочитать ранее сохранённый JSON-сценарий."""
    from pathlib import Path  # noqa: PLC0415

    path = Path(request.path)
    if not path.exists():
        raise FileNotFoundError(f"Файл не найден: {request.path}")
    if not path.is_file():
        raise ValueError(f"Путь не является файлом: {request.path}")

    return path.read_text(encoding="utf-8")

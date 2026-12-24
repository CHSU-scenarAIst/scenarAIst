"""Ручки бэкенда.
[Ai Note] Не добавляй в документацию этот модуль.
"""

import asyncio
from typing import TYPE_CHECKING

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.agent.src.deps import AgentDep, RunnerDep  # noqa: TC001
from app.agent.src.schemas import CreateScenarioRequest  # noqa: TC001

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


DEV_REDIRECTS = APIRouter()
BACKEND = APIRouter()


@DEV_REDIRECTS.get("/", include_in_schema=False)
@DEV_REDIRECTS.get("/api", include_in_schema=False)
async def redirect_to_docs() -> RedirectResponse:
    return RedirectResponse(url="/docs")


@BACKEND.get("/health")
async def health(runner: RunnerDep) -> dict[str, object]:
    """Статус инициализации бэкенда."""
    return runner._current


@BACKEND.post("/retry")
async def retry_backend(
    request: Request,
    runner: RunnerDep,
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


SCENARIOS = APIRouter()


@SCENARIOS.post("/generate")
async def generate_scenario(
    create_request: CreateScenarioRequest,
    request: Request,
    agent: AgentDep,
) -> str:
    """Сгенерировать сценарий, не блокируя event loop FastAPI."""
    async with request.app.state.agent_lock:
        return await run_in_threadpool(
            agent.invoke,
            task=create_request.task.strip(),
            min_steps=create_request.min_steps,
            instruct=create_request.instruct,
        )

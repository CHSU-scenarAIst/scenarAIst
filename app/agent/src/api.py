"""FastAPI backend for the ScenarAIst React interface."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.core import resolve_application_path
from app.agent.src.model import AgentModel

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

LOGGER = logging.getLogger(__name__)


class ReadScenarioRequest(BaseModel):
    """Путь к ранее сохранённому JSON-сценарию."""

    path: str = Field(min_length=1, description="Путь к JSON-файлу относительно каталога приложения.")


class GenerateScenarioRequest(BaseModel):
    """Параметры генерации Сценария."""

    task: str = Field(min_length=1, description="Задача для агента.")
    min_steps: int = Field(default=-1, description="Минимальное число шагов.")
    instruct: str = Field(default="", description="Дополнительная инструкция.")

    @field_validator("task")
    @classmethod
    def validate_task(cls, value: str) -> str:
        """Reject an empty task after trimming whitespace."""
        task = value.strip()
        if not task:
            raise ValueError("Задача не может быть пустой.")
        return task


def _log_progress(current: int, total: int, message: str) -> None:
    """Log the vector index build progress."""
    LOGGER.info("Индексация [%d/%d]: %s", current, total, message)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Build the agent before serving requests and release local storage on shutdown."""
    logging.basicConfig(
        filename=resolve_application_path("log-scenarAIst.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    LOGGER.info("Запуск FastAPI backend ScenarAIst.")

    model = AgentModel()
    try:
        await asyncio.to_thread(model.build, on_progress=_log_progress)
        agent = ScenarAIstAgent(model)
        await asyncio.to_thread(agent.build)

        application.state.agent = agent
        # ScenarAIstAgent.invoke() stores per-request state on the agent instance.
        # Serialize calls until that state is moved into an invocation-local object.
        application.state.agent_lock = asyncio.Lock()

        LOGGER.info("FastAPI backend готов принимать запросы.")
        yield
    finally:
        if model.vector_store is not None:
            await asyncio.to_thread(model.vector_store.storage.close)
        LOGGER.info("FastAPI backend остановлен.")


app = FastAPI(
    title="ScenarAIst API",
    description="HTTP API для пользовательского интерфейса ScenarAIst.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    """Return backend readiness."""
    return {"status": "ok"}


def _read_scenario_file(path: str) -> str | None:
    """Read an existing JSON scenario without allowing access outside the app directory."""
    application_directory = resolve_application_path(".")
    candidate = Path(path).expanduser()
    target = (
        candidate.resolve()
        if candidate.is_absolute()
        else (application_directory / candidate).resolve()
    )

    if not target.is_relative_to(application_directory) or target.suffix.lower() != ".json":
        return None

    try:
        if not target.is_file():
            return None
        return target.read_text(encoding="utf-8")
    except (OSError, ValueError, RuntimeError):
        LOGGER.warning("Не удалось прочитать файл сценария '%s'.", target, exc_info=True)
        return None


@app.post("/api/scenarios/read", response_class=PlainTextResponse)
async def read_scenario(payload: ReadScenarioRequest) -> PlainTextResponse:
    """Read an existing JSON scenario from the application directory."""
    content = await asyncio.to_thread(_read_scenario_file, payload.path)
    if content is None:
        raise HTTPException(status_code=404, detail="Сценарий не найден.")
    return PlainTextResponse(content)


@app.post("/api/scenarios/generate", response_class=PlainTextResponse)
async def generate_scenario(
    payload: GenerateScenarioRequest,
    request: Request,
) -> PlainTextResponse:
    """Generate or update one Scenario."""
    agent: ScenarAIstAgent | None = getattr(request.app.state, "agent", None)
    agent_lock: asyncio.Lock | None = getattr(request.app.state, "agent_lock", None)
    if agent is None or agent_lock is None:
        raise HTTPException(status_code=503, detail="Агент ещё не готов.")

    async with agent_lock:
        response = await run_in_threadpool(
            agent.invoke,
            payload.task,
            payload.min_steps,
            payload.instruct,
        )

    return PlainTextResponse(response)


def main() -> None:
    """Start the FastAPI backend."""
    uvicorn.run(
        "app.agent.src.api:app",
        host="127.0.0.1",
        port=8000,
        log_level="info",
    )


if __name__ == "__main__":
    main()

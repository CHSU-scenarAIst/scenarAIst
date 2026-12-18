"""FastAPI backend for the ScenarAIst React interface."""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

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


class BackendStartup:
    """Track backend initialization and broadcast progress events to connected clients."""

    def __init__(self) -> None:
        self.current: dict[str, object] = {
            "status": "idle",
            "stage": "waiting",
            "message": "Ожидание запуска backend.",
            "current": 0,
            "total": 0,
        }
        self.subscribers: set[asyncio.Queue[str]] = set()
        self.task: asyncio.Task[None] | None = None
        self.model: Any = None

    def publish(self, event: dict[str, object]) -> None:
        """Update the latest state and broadcast it to every SSE subscriber."""
        self.current = event
        payload = json.dumps(event, ensure_ascii=False)
        for subscriber in tuple(self.subscribers):
            if subscriber.full():
                with suppress(asyncio.QueueEmpty):
                    subscriber.get_nowait()
            subscriber.put_nowait(payload)

    def subscribe(self) -> asyncio.Queue[str]:
        """Create a subscriber and immediately send the latest progress state."""
        subscriber: asyncio.Queue[str] = asyncio.Queue(maxsize=8)
        self.subscribers.add(subscriber)
        subscriber.put_nowait(json.dumps(self.current, ensure_ascii=False))
        return subscriber

    def unsubscribe(self, subscriber: asyncio.Queue[str]) -> None:
        """Remove a disconnected client."""
        self.subscribers.discard(subscriber)

    def start(self, application: FastAPI) -> dict[str, object]:
        """Start initialization once; concurrent calls reuse the current attempt."""
        if self.current["status"] in {"starting", "ready"}:
            return self.current

        self.publish(
            {
                "status": "starting",
                "stage": "configuration",
                "message": "Чтение config.yaml и проверка конфигурации.",
                "current": 0,
                "total": 0,
            }
        )
        self.task = asyncio.create_task(self.initialize(application))
        return self.current

    async def initialize(self, application: FastAPI) -> None:
        """Load configuration, prepare collections, and build the agent."""
        try:
            model = await asyncio.to_thread(self._create_model)
            self.model = model
            self.publish(
                {
                    "status": "starting",
                    "stage": "collections",
                    "message": "Конфигурация прочитана. Подготовка модели и коллекций.",
                    "current": 0,
                    "total": 0,
                }
            )

            await self._build_model(model)

            self.publish(
                {
                    "status": "starting",
                    "stage": "agent",
                    "message": "Сборка графа и инструментов агента.",
                    "current": 0,
                    "total": 0,
                }
            )
            agent = await asyncio.to_thread(self._create_agent, model)
            application.state.agent = agent
            application.state.agent_lock = asyncio.Lock()

            self.publish(
                {
                    "status": "ready",
                    "stage": "ready",
                    "message": "Backend готов к работе.",
                    "current": 1,
                    "total": 1,
                }
            )
            LOGGER.info("FastAPI backend готов принимать запросы.")
        except Exception as error:
            LOGGER.exception("Не удалось запустить backend.")
            vector_store = getattr(self.model, "vector_store", None)
            storage = getattr(vector_store, "storage", None)
            self.model = None
            if storage is not None:
                try:
                    await asyncio.to_thread(storage.close)
                except Exception:
                    LOGGER.exception("Не удалось закрыть векторное хранилище после ошибки запуска.")
            self.publish(
                {
                    "status": "failed",
                    "stage": "failed",
                    "message": "Не удалось запустить backend.",
                    "error": str(error),
                    "current": 0,
                    "total": 0,
                }
            )

    @staticmethod
    def _create_model() -> Any:
        """Import and initialize the configured model in a worker thread."""
        from app.agent.src.model import AgentModel  # noqa: PLC0415

        return AgentModel()

    async def _build_model(self, model: Any) -> None:
        """Build the chat model and vector collections while forwarding progress."""
        loop = asyncio.get_running_loop()

        def report_progress(current: int, total: int, message: str) -> None:
            loop.call_soon_threadsafe(
                self.publish,
                {
                    "status": "starting",
                    "stage": "collections",
                    "message": message,
                    "current": current,
                    "total": total,
                },
            )

        # vec_db.py is kept unchanged. Its module-level progress function is
        # adapted here to the callback passed by the backend.
        from app.agent.src import vec_db  # noqa: PLC0415

        vec_db_module: Any = cast("Any", vec_db)
        original_notify_progress = vec_db_module.notify_progress
        vec_db_module.notify_progress = report_progress
        try:
            await asyncio.to_thread(model.build, on_progress=report_progress)
        finally:
            vec_db_module.notify_progress = original_notify_progress

        embed_config = getattr(model, "embed_cfg", None)
        collections = getattr(embed_config, "collections", None)
        if not collections:
            self.publish(
                {
                    "status": "starting",
                    "stage": "collections",
                    "message": "Коллекции не настроены. Индексация не требуется.",
                    "current": 1,
                    "total": 1,
                }
            )
        else:
            self.publish(
                {
                    "status": "starting",
                    "stage": "collections",
                    "message": "Обработка коллекций завершена.",
                    "current": 1,
                    "total": 1,
                }
            )

    @staticmethod
    def _create_agent(model: Any) -> Any:
        """Construct and compile the LangGraph agent in a worker thread."""
        from app.agent.src.agent import ScenarAIstAgent  # noqa: PLC0415

        agent = ScenarAIstAgent(model)
        agent.build()
        return agent

    async def close(self) -> None:
        """Stop an active initialization task and close the vector storage."""
        if self.task is not None and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)

        vector_store = getattr(self.model, "vector_store", None)
        storage = getattr(vector_store, "storage", None)
        if storage is not None:
            await asyncio.to_thread(storage.close)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Start the HTTP server without blocking it on model initialization."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    LOGGER.info("FastAPI server started; waiting for frontend initialization request.")
    startup = BackendStartup()
    application.state.backend_startup = startup
    startup.start(application)
    try:
        yield
    finally:
        await application.state.backend_startup.close()
        LOGGER.info("FastAPI backend stopped.")


app = FastAPI(
    title="ScenarAIst API",
    description="HTTP API для пользовательского интерфейса ScenarAIst.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/health")
async def health(request: Request) -> dict[str, object]:
    """Return backend startup status."""
    startup: BackendStartup = request.app.state.backend_startup
    return startup.current


@app.post("/api/backend/retry")
async def retry_backend(request: Request) -> dict[str, object]:
    """Retry backend initialization after a previous attempt has failed."""
    startup: BackendStartup = request.app.state.backend_startup
    return startup.start(request.app)


@app.get("/api/backend/events")
async def backend_events(request: Request) -> StreamingResponse:
    """Stream backend startup progress using Server-Sent Events."""
    startup: BackendStartup = request.app.state.backend_startup
    subscriber = startup.subscribe()

    async def events() -> AsyncIterator[str]:
        try:
            while not await request.is_disconnected():
                try:
                    payload = await asyncio.wait_for(subscriber.get(), timeout=15)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                else:
                    yield f"data: {payload}\n\n"
        finally:
            startup.unsubscribe(subscriber)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


def _read_scenario_file(path: str) -> str | None:
    """Read an existing JSON scenario without allowing access outside the app directory."""
    from app.agent.src.core import resolve_application_path  # noqa: PLC0415

    application_directory = resolve_application_path(".")
    candidate = Path(path).expanduser()
    target = candidate.resolve() if candidate.is_absolute() else (application_directory / candidate).resolve()

    if not target.is_relative_to(application_directory) or target.suffix.lower() != ".json":
        return None

    try:
        if not target.is_file():
            return None
        return target.read_text(encoding="utf-8")
    except OSError, ValueError, RuntimeError:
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
    agent = getattr(request.app.state, "agent", None)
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

"""FastAPI backend for the ScenarAIst React interface."""

import asyncio
import json
import logging
from contextlib import asynccontextmanager, suppress
from typing import TYPE_CHECKING

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from app.agent.src.agent import ScenarAIstAgent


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
    """Обработчик. Обработчик сигналов пользовательского интерфейса."""

    def __init__(self, agent: ScenarAIstAgent) -> None:
        """Конструктор обработчика сигналов пользовательского интерфейса."""
        # * Объект агента-Сценариста.
        self._agent = agent
        self.current: dict[str, object] = {
            "status": "idle",
            "stage": "waiting",
            "message": "Ожидание запуска backend.",
            "current": 0,
            "total": 0,
        }
        self.subscribers: set[asyncio.Queue[str]] = set()
        self.task: asyncio.Task[None] | None = None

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

    def start(self, _application: FastAPI) -> dict[str, object]:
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
        # self.task = asyncio.create_task(self.initialize(application))
        return self.current

    def initialize(self, _application: FastAPI) -> None:
        """Load configuration, prepare collections, and build the agent."""
        try:
            self.publish(
                {
                    "status": "starting",
                    "stage": "collections",
                    "message": "Конфигурация прочитана. Подготовка модели и коллекций.",
                    "current": 0,
                    "total": 0,
                }
            )

            self.publish(
                {
                    "status": "starting",
                    "stage": "agent",
                    "message": "Сборка графа и инструментов агента.",
                    "current": 0,
                    "total": 0,
                }
            )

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
            # vector_store = getattr(self.model, "vector_store", None)
            # storage = getattr(vector_store, "storage", None)
            # self.model = None
            # if storage is not None:
            #     try:
            #         await asyncio.to_thread(storage.close)
            #     except Exception:
            #         LOGGER.exception("Не удалось закрыть векторное хранилище после ошибки запуска.")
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

    async def close(self) -> None:
        """Stop an active initialization task and close the vector storage."""
        if self.task is not None and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)

        # vector_store = getattr(self.model, "vector_store", None)
        # storage = getattr(vector_store, "storage", None)
        # if storage is not None:
        #     await asyncio.to_thread(storage.close)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Start the HTTP server without blocking it on model initialization."""

    LOGGER.info("FastAPI server started; initializing backend in the background.")
    # startup = BackendStartup()
    # application.state.backend_startup = startup
    # startup.start(application)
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


# @app.post("/api/scenarios/create", response_class=PlainTextResponse)
# def create_scenario(self, task: str, min_steps: str, instruct: str) -> str:
#     """Создать или изменить один Сценарий."""
#     return self.agent.invoke(task, int(min_steps), instruct)

"""Фоновая инициализация агента и SSE-подписчики.
[Ai Note] Не добавляй в документацию этот модуль.
"""

import asyncio
import contextlib
import json
import logging
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from app.agent.src import __version__
from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.deps import ApiDep
from app.agent.src.model import ScenarAIstModelFactory
from app.agent.src.rest import BACKEND, SCENARIOS

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

    from app.agent.src.config import AppConfig


LOGGER = logging.getLogger(__name__)


class AgentRunner:
    """Управление жизненным циклом агента и SSE-рассылкой статуса."""

    def __init__(self) -> None:
        self._agent: ScenarAIstAgent | None = None
        self._current: dict[str, object] = {
            "status": "idle",
            "message": "Ожидание запуска.",
        }
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._task: asyncio.Task[None] | None = None

    @property
    def agent(self) -> ScenarAIstAgent | None:
        return self._agent

    def publish(self, event: dict[str, object]) -> None:
        """Обновить текущее состояние и разослать всем подписчикам."""
        self._current = event
        payload = json.dumps(event, ensure_ascii=False)
        for subscriber in tuple(self._subscribers):
            if subscriber.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    subscriber.get_nowait()
            subscriber.put_nowait(payload)

    def subscribe(self) -> asyncio.Queue[str]:
        """Создать подписчика и сразу отправить последнее состояние."""
        subscriber: asyncio.Queue[str] = asyncio.Queue(maxsize=8)
        self._subscribers.add(subscriber)
        subscriber.put_nowait(json.dumps(self._current, ensure_ascii=False))
        return subscriber

    def unsubscribe(self, subscriber: asyncio.Queue[str]) -> None:
        self._subscribers.discard(subscriber)

    def start(self, app: FastAPI) -> dict[str, object]:
        """Запустить инициализацию."""
        if self._current["status"] in {"starting", "ready"}:
            return self._current

        self.publish(
            {
                "status": "starting",
                "message": "Инициализация backend запущена.",
            }
        )
        self._task = asyncio.create_task(self._init(app))
        return self._current

    async def _init(self, app: FastAPI) -> None:
        """Загрузить модель и собрать агента вне event loop."""
        try:
            self.publish(
                {
                    "status": "starting",
                    "message": "Подготовка модели и коллекций.",
                }
            )

            cfg: AppConfig = app.state.config
            model = await run_in_threadpool(
                ScenarAIstModelFactory,
                chat_cfg=cfg.completion,
                embed_cfg=cfg.embeddings,
                # TODO реализовать on_progress
                on_progress=None,
            )

            self.publish(
                {
                    "status": "starting",
                    "message": "Сборка агента.",
                }
            )

            agent = ScenarAIstAgent(model=model, actions=cfg.actions)
            await run_in_threadpool(agent.build)

            self._agent = agent
            app.state.agent = agent

            self.publish(
                {
                    "status": "ready",
                    "message": "Backend готов к работе.",
                }
            )
            LOGGER.info("FastAPI backend готов принимать запросы.")

        except Exception as error:
            LOGGER.exception("Не удалось запустить backend.")
            self.publish(
                {
                    "status": "failed",
                    "message": "Не удалось запустить backend.",
                    "error": str(error),
                }
            )

    async def close(self) -> None:
        """Остановить фоновую задачу инициализации."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)


def create_app(cfg: AppConfig) -> FastAPI:
    """Создать ASGI-приложение и связать его компоненты."""
    runner = AgentRunner()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        LOGGER.info("FastAPI server started...")
        runner.start(app)
        try:
            yield
        finally:
            await runner.close()
            LOGGER.info("FastAPI backend stopped.")

    app = FastAPI(
        title="ScenarAIst API",
        description="HTTP API для пользовательского интерфейса ScenarAIst.",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.config = cfg
    app.state.runner = runner
    app.state.agent_lock = asyncio.Lock()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.backend.cors_origins_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_router = APIRouter(prefix="/api", dependencies=[ApiDep])
    api_router.include_router(BACKEND, prefix="/api")
    api_router.include_router(SCENARIOS, prefix="/api")
    app.include_router(api_router)
    return app

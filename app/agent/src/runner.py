"""Фоновая инициализация агента и SSE-подписчики."""

import asyncio
import contextlib
import json
import logging
from typing import TYPE_CHECKING

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.model import AgentModelBuilder

if TYPE_CHECKING:
    from fastapi import FastAPI

    from app.agent.src.config import AppConfig


LOGGER = logging.getLogger(__name__)


class AgentRunner:
    """Управление жизненным циклом агента и SSE-рассылкой прогресса."""

    def __init__(self) -> None:
        self._agent: ScenarAIstAgent | None = None
        self._current: dict[str, object] = {
            "status": "idle",
            "stage": "waiting",
            "message": "Ожидание запуска.",
            "current": 0,
            "total": 0,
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

    def start(self, application: FastAPI) -> dict[str, object]:
        """Запустить инициализацию (без блокировки)."""
        if self._current["status"] in {"starting", "ready"}:
            return self._current

        self.publish(
            {
                "status": "starting",
                "stage": "configuration",
                "message": "Чтение config.yaml и проверка конфигурации.",
                "current": 0,
                "total": 0,
            }
        )
        self._task = asyncio.create_task(self._initialize(application))
        return self._current

    async def _initialize(self, app: FastAPI) -> None:
        """Загрузить конфиг, собрать модель и агента."""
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

            cfg: AppConfig = app.state.config
            model = AgentModelBuilder(
                chat_cfg=cfg.completion,
                embed_cfg=cfg.embeddings,
                on_progress=None,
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

            agent = ScenarAIstAgent(
                retrievers=model.retrievers,
                actions=cfg.actions,
                system_prompt=cfg.completion.system_prompt,
                chat=model.chat,
                max_chat_invokes=cfg.completion.max_chat_invokes,
            )
            agent.build()

            self._agent = agent
            app.state.agent = agent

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
        """Остановить фоновую задачу инициализации."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

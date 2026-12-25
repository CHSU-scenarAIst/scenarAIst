"""Фоновая инициализация агента и SSE-подписчики.
! [Ai Note] Не добавляй в документацию этот модуль.
"""

import logging
from importlib.metadata import version

__version__ = version("scenaraist")

import asyncio
import contextlib
import json
from typing import TYPE_CHECKING

from starlette.concurrency import run_in_threadpool

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.model import ScenarAIstModel

if TYPE_CHECKING:
    from fastapi import FastAPI

    from app.agent.src.config import AppConfig

LOGGER = logging.getLogger(__name__)


class AgentRunner:
    """Управление жизненным циклом агента и SSE-рассылкой статуса."""

    def __init__(self) -> None:
        msg = "Ожидание запуска."
        self._current: dict[str, object] = {
            "status": "idle",
            "message": msg,
        }
        LOGGER.info(msg)
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._task: asyncio.Task[None] | None = None

    def subscribe(self) -> asyncio.Queue[str]:
        """Создать подписчика."""
        subscriber: asyncio.Queue[str] = asyncio.Queue(maxsize=8)
        self._subscribers.add(subscriber)
        subscriber.put_nowait(json.dumps(self._current, ensure_ascii=False))
        return subscriber

    def unsubscribe(self, subscriber: asyncio.Queue[str]) -> None:
        """Удалить подписчика."""
        self._subscribers.discard(subscriber)

    def start(self, app: FastAPI) -> dict[str, object]:
        """Запустить инициализацию."""
        if self._current["status"] in {"starting", "ready"}:
            return self._current

        msg = "Инициализация backend запущена."
        self._publish(
            {
                "status": "starting",
                "message": msg,
            }
        )
        LOGGER.info(msg)
        self._task = asyncio.create_task(self._init(app))
        return self._current

    async def close(self) -> None:
        """Остановить фоновую задачу инициализации."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _init(self, app: FastAPI) -> None:
        """Загрузить модель и собрать агента вне event loop."""
        try:
            msg = "Подготовка модели и коллекций."
            self._publish(
                {
                    "status": "starting",
                    "message": msg,
                }
            )
            LOGGER.info(msg)

            cfg: AppConfig = app.state.config
            model = await run_in_threadpool(
                ScenarAIstModel,
                chat_cfg=cfg.completion,
                embed_cfg=cfg.embeddings,
                # TODO реализовать on_progress
                on_progress=None,
            )

            msg = "Сборка агента."
            self._publish(
                {
                    "status": "starting",
                    "message": msg,
                }
            )
            LOGGER.info(msg)

            agent = ScenarAIstAgent(model=model, actions=cfg.actions)
            await run_in_threadpool(agent.build)
            app.state.agent = agent

            msg = "Backend готов принимать запросы."
            self._publish(
                {
                    "status": "ready",
                    "message": msg,
                }
            )
            LOGGER.info(msg)

        except Exception as error:
            err_msg = "Не удалось запустить backend."
            self._publish(
                {
                    "status": "failed",
                    "message": err_msg,
                    "error": str(error),
                }
            )
            LOGGER.info(err_msg)

    def _publish(self, event: dict[str, object]) -> None:
        """Обновить текущее состояние и разослать всем подписчикам."""
        self._current = event
        payload = json.dumps(event, ensure_ascii=False)
        for subscriber in tuple(self._subscribers):
            if subscriber.full():
                with contextlib.suppress(asyncio.QueueEmpty):
                    subscriber.get_nowait()
            subscriber.put_nowait(payload)

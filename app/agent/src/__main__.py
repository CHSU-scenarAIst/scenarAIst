"""Command-line entry point for the ScenarAIst FastAPI backend."""
# Фабрика ASGI-приложения ScenarAIst.

import logging
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import TYPE_CHECKING

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.src.config import AppConfig
from app.agent.src.rest import BACKEND, SCENARIOS
from app.agent.src.runner import AgentRunner

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator


__version__ = version("scenaraist")

LOGGER = logging.getLogger(__name__)


def main() -> int:
    """Запуск приложения."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    blank_line = "=" * 26
    LOGGER.info("\n%s\n%s\n%s", blank_line, "=== Запуск СценарИИста ===", blank_line)

    try:
        config_path = "config.yaml"
        config = AppConfig.from_file(config_path)
        LOGGER.info("Конфигурация загружена: %s", config_path)
    except Exception as e:
        LOGGER.exception("Критическая ошибка загрузки конфигурации.", exc_info=e)
        return -1

    app = create_app(config)

    backend_cfg = config.backend
    uvicorn.run(
        app,
        host=backend_cfg.host,
        port=backend_cfg.port,
        log_level=backend_cfg.log_level,
    )
    return 0


def create_app(config: AppConfig) -> FastAPI:
    """Создать ASGI-приложение и связать его компоненты."""
    runner = AgentRunner()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncGenerator[None]:
        LOGGER.info("FastAPI server started; initializing agent in the background.")
        runner.start(application)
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
    app.state.config = config
    app.state.runner = runner

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.backend.cors_origins_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # /api/backend/* — здоровье, SSE, повторный запуск
    app.include_router(BACKEND, prefix="/api")
    # /api/scenarios/* — генерация и чтение сценариев
    app.include_router(SCENARIOS, prefix="/api")

    return app


if __name__ == "__main__":
    raise SystemExit(main())

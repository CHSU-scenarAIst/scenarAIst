"""Фабрика ASGI-приложения ScenarAIst.
Command-line entry point for the ScenarAIst FastAPI backend.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import TYPE_CHECKING

import uvicorn
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.src.config import AppConfig
from app.agent.src.deps import require_api_key
from app.agent.src.rest import BACKEND, SCENARIOS
from app.agent.src.runner import AgentRunner

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

LOGGER = logging.getLogger(__name__)
__version__ = version("scenaraist")


def main() -> int:
    """Запуск приложения."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    blank_line = "=" * 26
    LOGGER.info("\n%s\n%s\n%s", blank_line, "=== Запуск СценарИИста ===", blank_line)

    try:
        cfg = AppConfig.from_file()
        LOGGER.info("Конфигурация загружена.\n%s", cfg.model_dump_json())
    except Exception as e:
        LOGGER.exception("Критическая ошибка загрузки конфигурации.", exc_info=e)
        return -1

    app = create_app(cfg)

    uvicorn.run(
        app,
        # factory=True,
        host=cfg.backend.host,
        port=cfg.backend.port,
        log_level=cfg.backend.log_level,
        # workers=1,
    )
    return 0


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
    # TODO зачем? Если планируется многопоточность?
    app.state.agent_lock = asyncio.Lock()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.backend.cors_origins_list,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_router = APIRouter(dependencies=[require_api_key])
    api_router.include_router(BACKEND, prefix="/api", tags=["backend"])
    api_router.include_router(SCENARIOS, prefix="/api/scenarios", tags=["scenarios"])
    app.include_router(api_router)
    return app


if __name__ == "__main__":
    raise SystemExit(main())

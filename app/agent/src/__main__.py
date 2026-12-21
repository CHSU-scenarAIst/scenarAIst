"""Фабрика ASGI-приложения ScenarAIst.
Command-line entry point for the ScenarAIst FastAPI backend.
"""

import logging

import uvicorn

from app.agent.src.config import AppConfig
from app.agent.src.runner import create_app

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


if __name__ == "__main__":
    raise SystemExit(main())

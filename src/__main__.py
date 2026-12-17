"""Command-line entry point for the ScenarAIst desktop application.
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику ради других модулей.
"""

import argparse
import logging
import sys

from src.agent.agent import ScenarAIstAgent
from src.agent.model import AgentModel
from src.handler import ImplBackendHandler
from src.ui import UserInterface
from src.utils import resolve_application_path

LOGGER = logging.getLogger(__name__)


def main() -> int:
    """Запуск приложения."""
    argv, write_response = _parse_arguments()
    logging.basicConfig(
        filename=resolve_application_path("log-scenarAIst.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    blank_line = "=" * 26
    LOGGER.info("\n%s\n%s\n%s", blank_line, "=== Запуск СценарИИста ===", blank_line)

    agent: ScenarAIstAgent | None = None
    ui = UserInterface(argv, write_response)

    try:
        model = AgentModel()
        model.build(on_progress=ui.progress)
        agent = ScenarAIstAgent(model)
        agent.build()
    except Exception as e:
        LOGGER.exception("Критическая ошибка сборки агента.", exc_info=e)
        ui.critical(str(e).strip() or type(e).__name__)
        return -1
    finally:
        ui.close()

    handler = ImplBackendHandler(agent)

    try:
        return ui.run(handler)
    except Exception as e:
        LOGGER.exception("Критическая ошибка работы UI.", exc_info=e)
        ui.critical(str(e).strip() or type(e).__name__)
        return -1


def _parse_arguments() -> tuple[list[str], bool]:
    """Parse application options and leave Qt-specific arguments untouched."""
    parser = argparse.ArgumentParser(
        prog="scenaraist",
        description="Запуск настольного приложения ScenarAIst.",
    )
    parser.add_argument(
        "--write-response",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Сохранять ответы агента в файлы (по умолчанию включено).",
    )
    arguments, qt_arguments = parser.parse_known_args()
    return [sys.argv[0], *qt_arguments], arguments.write_response


if __name__ == "__main__":
    raise SystemExit(main())

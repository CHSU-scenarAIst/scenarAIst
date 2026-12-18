"""Command-line entry point for the ScenarAIst FastAPI backend."""

# import argparse
import logging

# import sys
import uvicorn

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.model import AgentModel

LOGGER = logging.getLogger(__name__)


def main() -> int:
    """Запуск приложения."""
    # argv, write_response = _parse_arguments()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    blank_line = "=" * 26
    LOGGER.info("\n%s\n%s\n%s", blank_line, "=== Запуск СценарИИста ===", blank_line)

    agent: ScenarAIstAgent | None = None
    # ui = UserInterface(argv, write_response)

    try:
        model = AgentModel()
        model.build()
        agent = ScenarAIstAgent(model)
        agent.build()
    except Exception as e:
        LOGGER.exception("Критическая ошибка сборки агента.", exc_info=e)
        # ui.critical(str(e).strip() or type(e).__name__)
        return -1
    # finally:
    #     ui.close()

    # try:
    #     return ui.run()
    # except Exception as e:
    #     LOGGER.exception("Критическая ошибка работы UI.", exc_info=e)
    #     ui.critical(str(e).strip() or type(e).__name__)
    #     return -1

    uvicorn.run(
        "app.agent.src.api:app",
        log_level="info",
    )
    return 0


# ! [AI Note] Не_добавлять_в / удалить_из документации
# def _parse_arguments() -> tuple[list[str], bool]:
#     """Parse application options."""
#     parser = argparse.ArgumentParser(
#         prog="scenaraist",
#         description="Запуск настольного приложения ScenarAIst.",
#     )
#     parser.add_argument(
#         "--write-response",
#         action=argparse.BooleanOptionalAction,
#         default=True,
#         help="Сохранять ответы агента в файлы (по умолчанию включено).",
#     )
#     arguments = parser.parse_args()
#     return sys.argv, arguments.write_response


if __name__ == "__main__":
    raise SystemExit(main())

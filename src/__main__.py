import logging
import sys

from src.agent.agent import ScenarAIstAgent
from src.app_paths import resolve_application_path
from src.handler import ImplBackendHandler
from src.ui import UserInterface

LOGGER = logging.getLogger(__name__)


# TODO передавать write_response как аргумент в терминале вместо агрумента в main
def main(write_response: bool = True) -> int:
    """Запуск приложения."""
    logging.basicConfig(
        filename=resolve_application_path("log-scenarAIst.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    blank_line = "=" * 26
    LOGGER.info("\n%s\n%s\n%s", blank_line, "=== Запуск СценарИИста ===", blank_line)
    argv = sys.argv

    agent: ScenarAIstAgent | None = None
    try:
        ui = UserInterface(argv, write_response)
        agent = ScenarAIstAgent(on_progress=ui.progress)
        agent.build()
    except Exception as e:
        LOGGER.exception("Критическая ошибка сборки агента.", exc_info=e)
        ui.critical(str(e).strip() or type(e).__name__)
        return -1
    finally:
        ui.close()

    try:
        handler = ImplBackendHandler(agent)
        return ui.run(handler)
    except Exception as e:
        LOGGER.exception("Критическая ошибка сброки UI.", exc_info=e)
        ui.critical(str(e).strip() or type(e).__name__)
        return -1
    finally:
        agent.close()


if __name__ == "__main__":
    raise SystemExit(main(False))

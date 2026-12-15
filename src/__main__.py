import logging
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from src.agent.agent import ScenarAIstAgent
from src.ui.handler import InvokeAgent, UserInterface

LOGGER = logging.getLogger(__name__)


# TODO передавать write_response как аргумент в терминале
def main(write_response: bool = True) -> int:
    """Запуск приложения."""
    logging.basicConfig(
        filename="log-scenarAIst.log",
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    blank_line = "=" * 26
    LOGGER.info("\n%s\n%s\n%s", blank_line, "=== Запуск СценарИИста ===", blank_line)
    agent: ScenarAIstAgent | None = None
    application: QApplication | None = None

    try:
        existing_application = QApplication.instance()
        if existing_application is None:
            application = QApplication(sys.argv)
        elif isinstance(existing_application, QApplication):
            application = existing_application
        else:
            raise RuntimeError(
                "Ожидался QApplication, получен "
                f"{type(existing_application).__name__}."
            )

        application.setApplicationName("scenaraist")

        agent = ScenarAIstAgent().build()
        invoker = ImplInvoke(agent)
        ui = UserInterface(sys.argv, invoker, write_response)
        return ui.run()
    except Exception as error:
        LOGGER.exception("Критическая ошибка приложения.")
        message = str(error).strip() or type(error).__name__
        print(f"Не удалось запустить ScenarAIst:\n\n{message}", file=sys.stderr)
        if application is not None:
            try:
                QMessageBox.critical(None, "Ошибка запуска ScenarAIst", message)
            except Exception:
                LOGGER.exception("Не удалось показать сообщение об ошибке запуска.")
        return -1
    finally:
        if agent is not None:
            try:
                agent.close()
            except Exception:
                LOGGER.exception("Не удалось корректно закрыть ресурсы агента.")


class ImplInvoke(InvokeAgent):
    """Реализация интерфейса `Invoke`."""

    def __init__(self, agent: ScenarAIstAgent):
        self._agent = agent

    def invoke(self, task: str, min_steps: int, add_instruct: str) -> str:
        return self._agent.invoke(task, min_steps, add_instruct)


if __name__ == "__main__":
    raise SystemExit(main(False))

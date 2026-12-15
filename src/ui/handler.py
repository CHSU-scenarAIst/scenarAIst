"""Сборка и обработка сигналов UI."""

import csv
import logging
import secrets
import shutil
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import (
    QMessageLogContext,
    QObject,
    QStandardPaths,
    QtMsgType,
    Signal,
    Slot,
    qInstallMessageHandler,
)
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

LOGGER = logging.getLogger(__name__)

RESPONSE_TYPE = ".json"


# ! [AI Note] Не_добавлять_в / удалить_из документации
def _resolve_save_path(path: str, name: str) -> Path:
    if not name or name in {".", ".."}:
        raise ValueError("Не задано корректное имя файла.")
    if path:
        relative_dir = Path(path)
        if relative_dir.is_absolute():
            raise ValueError("Каталог сохранения должен быть относительным.")

        app_data_location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        if not app_data_location:
            raise RuntimeError("Qt не определил системный каталог данных приложения.")

        app_data = Path(app_data_location).resolve()
        path_dir = (app_data / relative_dir).resolve()
        if not path_dir.is_relative_to(app_data):
            raise ValueError("Путь сохранения выходит за пределы каталога приложения.")

        if Path(name).name != name or "/" in name or chr(92) in name:
            raise ValueError("Имя файла не должно содержать путь или разделители.")

        file_name = Path(name)
        if file_name.suffix.lower() != RESPONSE_TYPE:
            file_name = file_name.with_suffix(RESPONSE_TYPE)
        return path_dir / file_name

    file_path = Path(name).expanduser()
    if not file_path.is_absolute():
        raise ValueError("Для пустого каталога требуется абсолютный путь к файлу.")

    if not file_path.suffix:
        file_path = file_path.with_suffix(RESPONSE_TYPE)
    if file_path.suffix.lower() != RESPONSE_TYPE:
        raise ValueError("Разрешено сохранять только файлы JSON.")
    if file_path.is_symlink():
        raise ValueError("Сохранение в символическую ссылку запрещено.")

    return file_path.parent.resolve() / file_path.name


class InvokeAgent(Protocol):
    """ВызовАгента. Интерфейс для работы с агентом-Сценаристом."""

    def invoke(self, task: str, min_steps: int, add_instruct: str) -> str:
        """Интерфейс метода отправки запросов агенту."""
        ...


class HandlerBackend(QObject):
    """Обработчик. Обработчик сигналов пользовательского интерфейса."""

    # ! [AI Note] Не_добавлять_в / удалить_из документации параметры `write_response`, `parent`
    def __init__(self, invoker: InvokeAgent, write_response: bool, parent: QObject | None = None) -> None:
        """Конструктор обработчика сигналов пользовательского интерфейса."""
        super().__init__(parent)
        # * Объект вызова агента-Сценариста.
        self._invoker = invoker
        # ! [AI Note] Не_добавлять_в / удалить_из документации
        self._write_response = write_response

    @Slot(str, str, str, str)
    def createOne(self, uid: str, task: str, min_steps: str, instruct: str) -> None:  # noqa: N802
        """Создать или изменить один Сценарий."""
        validated_min_steps = max(0, int(min_steps))
        response = self._invoker.invoke(task, validated_min_steps, instruct)
        self.responseReady.emit(uid, response, self._write_response)

    @Slot(str, result=list)
    def readLinesFromFile(self, path: str) -> list[str]:  # noqa: N802
        """Прочитать задачи (1 задача = 1 строка) из файла."""
        file_path = Path(path)
        if not file_path.exists():
            return []
        with file_path.open(encoding="utf-8") as fh:
            return [line.strip() for line in fh if line.strip()]

    @Slot(str, str, str)
    def save(self, path: str, name: str, response: str) -> None:
        """Сохранить ответ атомарно; прежнюю версию сохранить в .bak."""
        file_path = _resolve_save_path(path, name)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path = file_path.with_suffix(file_path.suffix + ".bak")
        if file_path.is_symlink() or backup_path.is_symlink():
            raise ValueError("Сохранение в символическую ссылку запрещено.")

        temporary_path: Path | None = None
        try:
            if file_path.exists():
                shutil.copy2(file_path, backup_path)

            for _ in range(10):
                candidate_path = file_path.with_name(
                    f".{file_path.name}.{secrets.token_hex(16)}.tmp"
                )
                try:
                    candidate_path.touch(mode=0o600, exist_ok=False)
                except FileExistsError:
                    continue

                temporary_path = candidate_path
                break
            else:
                raise FileExistsError("Не удалось создать уникальный временный файл.")

            if temporary_path is None:
                raise RuntimeError("Не удалось создать временный файл для сохранения.")

            with temporary_path.open("w", encoding="utf-8") as temporary_file:
                temporary_file.write(response)

            temporary_path.replace(file_path)
            temporary_path = None
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            LOGGER.exception("Не удалось сохранить ответ в '%s'.", file_path)
            raise

    @Slot(str, result="QVariantList")
    def readAsCSV(self, text: str) -> list[str | int]:  # noqa: N802
        """Прочитать задачу как строку CSV."""
        parts = next(csv.reader([text]), [])
        if not parts:
            return ["", -1, ""]
        task, *args = parts
        min_steps = int(s) if args and (s := args[0].strip()).isdigit() else -1
        instruct = i if len(args) > 1 and (i := args[1].strip()) else ""
        return [task, min_steps, instruct]

    @Slot(str, result=str)
    def readAsBackRequest(self, path: str) -> str:  # noqa: N802
        """Прочитать существующий Сценарий."""
        file_path = Path(path)
        if not file_path.exists():
            LOGGER.warning("Сохранённый Сценарий '%s' не найден.", file_path)
            return ""
        try:
            return file_path.read_text(encoding="utf-8")
        except Exception as e:
            LOGGER.exception("Не удалось прочитать Сценарий '%s'.", file_path, exc_info=e)
            return ""

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    responseReady = Signal(str, str, bool)  # noqa: N815

    @Slot(str)
    def copyToClipboard(self, input: str) -> None:  # noqa: N802
        QGuiApplication.clipboard().setText(input)

    @Slot(result=str)
    def clipboardText(self) -> str:  # noqa: N802
        return QGuiApplication.clipboard().text() or ""


class UserInterface:
    """ИнтерфейсПользователя. Сборщик пользовательского интерфейса."""

    # ! [AI Note] Не_добавлять_в / удалить_из документации параметры `argv`, `write_response`
    def __init__(self, argv: list[str], invoker: InvokeAgent, write_response: bool):
        """Конструктор сборщика пользовательского интерфейса."""
        qml_dir = Path(__file__).parent / "qml"
        qml_main_path = qml_dir / "Main.qml"

        # ! [AI Note] Не_добавлять_в / удалить_из документации
        def qt_message_handler(mode: QtMsgType, _context: QMessageLogContext, message: str) -> None:
            out = f"{message}"
            if mode == QtMsgType.QtInfoMsg:
                LOGGER.debug(out)
            if mode == QtMsgType.QtInfoMsg:
                LOGGER.info(out)
            elif mode == QtMsgType.QtWarningMsg:
                LOGGER.warning(out)
            elif mode == QtMsgType.QtCriticalMsg:
                LOGGER.exception(out)
            elif mode == QtMsgType.QtFatalMsg:
                raise RuntimeError("Необработанное исключение из QML: %s", out)

        qInstallMessageHandler(qt_message_handler)
        # * Объект UI.
        self._app = QGuiApplication(argv)
        self._app.setApplicationName("scenaraist")
        # * Объект движка UI.
        self._engine = QQmlApplicationEngine()
        self._engine.addImportPath(qml_dir)
        # * Объект обработчика сигналов UI.
        self._handler_backend = HandlerBackend(invoker, write_response)
        self._engine.rootContext().setContextProperty("handlerBackend", self._handler_backend)
        self._engine.load(qml_main_path)

    def run(self) -> int:
        """Запустить пользовательский интерфейс."""
        if not self._engine.rootObjects():
            raise RuntimeError("Нет объектов для отрисовки")
        exit_code = self._app.exec()
        del self._engine
        return exit_code

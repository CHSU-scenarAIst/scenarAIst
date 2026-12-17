"""Пакет 'Пользовательский интерфейс'."""

from importlib.metadata import version

__version__ = version("scenaraist")

# ? На будущее
# Настройка параметров генерации (получение данных парсингом_файла/из БД параметров оборудования):
#   - Форма выбора производственного цеха
#   - Форма выбора типа оборудования
#   - Форма выбора модели оборудования
# Асинхронная обработка очереди задач с анимацией прогресса по каждой задаче.
# Диалог выхода:
#   - использовать системные окна подтверждения
#   - цветовая обводка активного выбора кнопки
# Установка курсора
#   - при добавлении задачи должен работать при 0 стартовых полей
#   - при удалении задачи должен ставить фокус на последнее поле
# Перейти на базовые .qm файлы с локализацией (самый распространённый подход)
# Динамическое количество рядов горячих клавиш в зависимости от ширины занимаемого пространства
# Единые опции горяих клавиш и выбора мышкой из строки меню:
#   - Загрузить из файла
#   - Сохранить как...
#   - Установка режима из выпадающего списка


import logging
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QMessageLogContext, QObject, Qt, QtMsgType, Signal, Slot, qInstallMessageHandler
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

LOGGER = logging.getLogger(__name__)


class IBackendHandler(Protocol):
    """Обработчик. Интерфейс обработчика сигналов пользовательского интерфейса."""

    def create_one(self, task: str, min_steps: str, instruct: str) -> str:
        """Создать или изменить один Сценарий."""
        ...

    def read_lines_from_file(self, path: str) -> list[str]:
        """Прочитать задачи (1 задача = 1 строка) из файла."""
        ...

    def save(self, path: str, name: str, response: str) -> None:
        """Сохранить ответ атомарно; прежнюю версию сохранить в .bak."""
        ...

    def read_as_csv(self, text: str) -> list[str | int]:
        """Прочитать задачу как строку CSV."""
        ...

    def read_as_back_request(self, path: str) -> str:
        """Прочитать существующий Сценарий."""
        ...


class UserInterface:
    """ИнтерфейсПользователя. Сборщик пользовательского интерфейса."""

    # ! [AI Note] Не_добавлять_в / удалить_из документации `argv`, `write_response`
    def __init__(self, argv: list[str], write_response: bool):
        """Сборка пользовательского интерфейса."""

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

        # * Объект UI. QApplication должен быть создан до любых GUI-объектов Qt.
        self._app = QApplication(argv)
        self._app.setApplicationName("scenaraist")

        qml_dir = Path(__file__).parent / "qml"
        qml_main_path = qml_dir / "Main.qml"
        # ! [AI Note] Не_добавлять_в / удалить_из документации `self._engine`
        self._engine = QQmlApplicationEngine()
        self._engine.addImportPath(qml_dir)
        # ! [AI Note] Не_добавлять_в / удалить_из документации `self.progress`
        self.progress = IndexProgress(self._app)
        # ! [AI Note] Не_добавлять_в / удалить_из документации `self._backend`
        self._backend = QtBackend(self._handler, write_response)
        self._engine.rootContext().setContextProperty("handlerBackend", self._backend)
        self._engine.load(qml_main_path)

    def run(self, handler: IBackendHandler) -> int:
        """Запустить пользовательский интерфейс."""
        if not self._engine.rootObjects():
            raise RuntimeError("Нет объектов для отрисовки")
        self._backend.set_handler(handler)
        exit_code = self._app.exec()
        del self._engine
        return exit_code

    # ! [AI Note] Не_добавлять_в / удалить_из документации
    def critical(self, message: str) -> None:
        """Отправить сигнал UI."""
        QMessageBox.critical(None, "Ошибка запуска ScenarAIst", message)

    def close(self) -> None:
        if self.progress is not None:
            self.progress.close()


# ! [AI Note] Секция не_добавлять_в / удалить_из документации


class IndexProgress:
    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._dialog = QProgressDialog("Подготовка базы знаний...", "", 0, 0)
        self._dialog.setWindowTitle("Подготовка базы знаний")
        self._dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        self._dialog.setMinimumDuration(0)
        self._dialog.setAutoClose(False)
        self._dialog.setAutoReset(False)

    def __call__(self, current: int, total: int, message: str) -> None:
        self._dialog.setLabelText(message)
        self._dialog.setRange(0, total)
        if total > 0:
            self._dialog.setValue(min(current, total))
        if not self._dialog.isVisible():
            self._dialog.show()
        self._app.processEvents()

    def close(self) -> None:
        self._dialog.close()


class QtBackend(QObject):
    responseReady = Signal(str, str, bool)  # noqa: N815

    def __init__(
        self,
        handler: IBackendHandler | None,
        write_response: bool,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._handler = handler
        self._write_response = write_response

    def set_handler(self, handler: IBackendHandler) -> None:
        """Подключить прикладной обработчик после его создания."""
        self._handler = handler

    @Slot(str, str, str, str)
    def createOne(self, uid: str, task: str, min_steps: str, instruct: str) -> None:  # noqa: N802
        if self._handler is None:
            LOGGER.error("Запрос '%s' не отправлен: обработчик приложения не подключён.", uid)
            return

        response = self._handler.create_one(task, min_steps, instruct)
        self.responseReady.emit(uid, response, self._write_response)

    @Slot(str, result=list)
    def readLinesFromFile(self, path: str) -> list[str]:  # noqa: N802
        return self._handler.read_lines_from_file(path) if self._handler is not None else []

    @Slot(str, str, str)
    def save(self, path: str, name: str, response: str) -> None:
        if self._handler is not None:
            self._handler.save(path, name, response)

    @Slot(str, result="QVariantList")
    def readAsCSV(self, text: str) -> list[str | int]:  # noqa: N802
        return self._handler.read_as_csv(text) if self._handler is not None else []

    @Slot(str, result=str)
    def readAsBackRequest(self, path: str) -> str:  # noqa: N802
        return self._handler.read_as_back_request(path) if self._handler is not None else ""

    @Slot(str)
    def copyToClipboard(self, input: str) -> None:  # noqa: N802
        QGuiApplication.clipboard().setText(input)

    @Slot(result=str)
    def clipboardText(self) -> str:  # noqa: N802
        return QGuiApplication.clipboard().text() or ""

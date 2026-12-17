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
from typing import Protocol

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
    def __init__(self, argv: list[str], write_response: bool) -> None:
        """Сборка пользовательского интерфейса."""
        # ! [AI Note] Не_добавлять_в / удалить_из документации `self.progress`
        self.progress = IndexProgress(None)
        LOGGER.info("React UI должен быть запущен отдельно: cd my-react-router-app && npm run dev")

    def run(self, _handler: IBackendHandler) -> int:
        """Запускает пользовательский интерфейс."""
        LOGGER.info("Python UI — заглушка. React UI запущен отдельно.")
        return 0

    def critical(self, message: str) -> None:
        """Выводит критическую ошибку."""
        LOGGER.critical("Критическая ошибка: %s", message)

    def close(self) -> None:
        if self.progress is not None:
            self.progress.close()


# ! [AI Note] Секция не_добавлять_в / удалить_из документации


class IndexProgress:
    def __init__(self, app: None) -> None:
        "..."
        pass

    def __call__(self, current: int, total: int, message: str) -> None:
        "..."
        pass

    def close(self) -> None:
        "..."
        pass

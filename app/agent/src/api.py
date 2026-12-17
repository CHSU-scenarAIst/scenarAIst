"""Обработка сигналов UI.
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

import csv
import logging
import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from app.agent.src.core import resolve_save_path

if TYPE_CHECKING:
    from app.agent.src.agent import ScenarAIstAgent

LOGGER = logging.getLogger(__name__)


# TODO Переписать на fastapi


class UserInterface:
    """Обработчик. Обработчик сигналов пользовательского интерфейса."""

    # ! [AI Note] Не_добавлять_в / удалить_из документации `argv`, `write_response`
    def __init__(self, argv: list[str], agent: ScenarAIstAgent, write_response: bool) -> None:
        """Сборка пользовательского интерфейса."""
        # * Объект агента-Сценариста.
        self._agent = agent
        # ! [AI Note] Не_добавлять_в / удалить_из документации `self.progress`
        self.progress = IndexProgress(None)
        LOGGER.info("React UI должен быть запущен отдельно: cd my-react-router-app && npm run dev")

    def run(self) -> int:
        """Запускает пользовательский интерфейс."""
        LOGGER.info("Python UI — заглушка. React UI запущен отдельно.")
        return 0

    def critical(self, message: str) -> None:
        """Выводит критическую ошибку."""
        LOGGER.critical("Критическая ошибка: %s", message)

    def close(self) -> None:
        if self.progress is not None:
            self.progress.close()

    def create_one(self, task: str, min_steps: str, instruct: str) -> str:
        """Создать или изменить один Сценарий."""
        return self._agent.invoke(task, int(min_steps), instruct)

    def read_lines_from_file(self, path: str) -> list[str]:
        """Прочитать задачи (1 задача = 1 строка) из файла."""
        file_path = Path(path)
        if not file_path.exists():
            return []
        with file_path.open(encoding="utf-8") as fh:
            return [line.strip() for line in fh if line.strip()]

    def save(self, path: str, name: str, response: str) -> None:
        """Сохранить ответ атомарно; прежнюю версию сохранить в .bak."""
        file_path = resolve_save_path(path, name)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path = file_path.with_suffix(file_path.suffix + ".bak")
        if file_path.is_symlink() or backup_path.is_symlink():
            raise ValueError("Сохранение в символическую ссылку запрещено.")

        temporary_path: Path | None = None
        try:
            if file_path.exists():
                shutil.copy2(file_path, backup_path)

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=file_path.parent,
                prefix=f".{file_path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(response)

            temporary_path.replace(file_path)
            temporary_path = None
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            LOGGER.exception("Не удалось сохранить ответ в '%s'.", file_path)
            raise

    def read_as_csv(self, text: str) -> list[str | int]:
        """Прочитать задачу как строку CSV."""
        parts = next(csv.reader([text]), [])
        if not parts:
            return ["", -1, ""]
        task, *args = parts
        min_steps = int(s) if args and (s := args[0].strip()).isdigit() else -1
        instruct = i if len(args) > 1 and (i := args[1].strip()) else ""
        return [task, min_steps, instruct]

    def read_as_back_request(self, path: str) -> str:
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

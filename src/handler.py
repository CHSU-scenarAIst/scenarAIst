"""Сборка и обработка сигналов UI."""

import csv
import logging
import shutil
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from src.app_paths import application_directory
from src.ui import IBackendHandler

if TYPE_CHECKING:
    from src.agent.agent import ScenarAIstAgent

LOGGER = logging.getLogger(__name__)
RESPONSE_TYPE = ".json"


class ImplBackendHandler(IBackendHandler):
    """Обработчик. Обработчик сигналов пользовательского интерфейса."""

    def __init__(self, agent: ScenarAIstAgent) -> None:
        """Конструктор обработчика сигналов пользовательского интерфейса."""
        # * Объект агента-Сценариста.
        self._agent = agent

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
        file_path = _resolve_save_path(path, name)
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


# TODO упростить
def _resolve_save_path(path: str, name: str) -> Path:
    if not name or name in {".", ".."}:
        raise ValueError("Не задано корректное имя файла.")
    if path:
        relative_dir = Path(path)
        if relative_dir.is_absolute():
            raise ValueError("Каталог сохранения должен быть относительным.")

        app_dir = application_directory().resolve()
        path_dir = (app_dir / relative_dir).resolve()
        if not path_dir.is_relative_to(app_dir):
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

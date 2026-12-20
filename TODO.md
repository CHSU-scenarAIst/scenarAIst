# TODO

- [ ] `app/ui/i18n/ru/old` : распределить перевод из старого файла в новые файлы.
- [ ] переписать на TS и переместить во фронтенд.

```py
    # ! Чтение Сценария должно быть только на фронте
    @SCENARIOS.post("/read", response_class=PlainTextResponse)
    async def read_scenario(
        request: ReadScenarioRequest,
    ) -> str:
        """Прочитать ранее сохранённый JSON-сценарий."""

        path = Path(request.path)
        if not path.exists():
            raise FileNotFoundError(f"Файл не найден: {request.path}")
        if not path.is_file():
            raise ValueError(f"Путь не является файлом: {request.path}")

        return path.read_text(encoding="utf-8")


    class ReadScenarioRequest(BaseModel):
        """Путь к ранее сохранённому Сценарию."""

        path: str = Field(min_length=1, description="Путь к файлу относительно каталога приложения.")


    # ! Обработка параметров ввода и сохранения Сценария должна быть только на фронте
    def read_as_csv(text: str) -> list[str | int]:
        """Прочитать задачу как строку CSV."""
        parts = next(csv.reader([text]), [])
        if not parts:
            return ["", -1, ""]
        task, *args = parts
        min_steps = int(s) if args and (s := args[0].strip()).isdigit() else -1
        instruct = i if len(args) > 1 and (i := args[1].strip()) else ""
        return [task, min_steps, instruct]

    def read_lines_from_file(path: str) -> list[str]:
        """Прочитать задачи (1 задача = 1 строка) из файла."""
        file_path = Path(path)
        if not file_path.exists():
            return []
        with file_path.open(encoding="utf-8") as fh:
            return [line.strip() for line in fh if line.strip()]

    def read_scenario(path: str) -> str:
        """Прочитать существующий Сценарий."""
        file_path = Path(path)
        if not file_path.exists():
            msg = f"Сохранённый Сценарий '{file_path}' не найден."
            LOGGER.warning(msg)
            return msg
        try:
            return file_path.read_text(encoding="utf-8")
        except Exception as e:
            msg = f"Не удалось прочитать Сценарий '{file_path}'."
            LOGGER.exception(msg, exc_info=e)
            return msg

    def save(path: str, name: str, response: str) -> None:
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

```

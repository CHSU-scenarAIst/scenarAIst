# TODO

- [x] Исправить ошибку без перехода на старую версию TS и патчинга библиотек. Возможно стоит перейти на другую библиотеку:

```md
[typesafe-i18n] generating files for TypeScript version: '7.1.x'
[typesafe-i18n] options: {
baseLocale: 'ru',
adapter: 'react',
esmImports: true,
outputPath: './i18n/'
}
[typesafe-i18n] watcher started in: './i18n/'
file:///home/grish/Documents/scenarAIst/node_modules/typesafe-i18n/cli/typesafe-i18n.mjs:22859
const program3 = ts.createProgram([languageFilePath], {
^

TypeError: ts.createProgram is not a function
at transpileTypescriptFiles (file:///home/grish/Documents/scenarAIst/node_modules/typesafe-i18n/cli/typesafe-i18n.mjs:22859:23)
at parseLanguageFile (file:///home/grish/Documents/scenarAIst/node_modules/typesafe-i18n/cli/typesafe-i18n.mjs:22889:28)
at async getBaseTranslations (file:///home/grish/Documents/scenarAIst/node_modules/typesafe-i18n/cli/typesafe-i18n.mjs:22920:24)
at async parseAndGenerate (file:///home/grish/Documents/scenarAIst/node_modules/typesafe-i18n/cli/typesafe-i18n.mjs:22954:24)
at async startGenerator (file:///home/grish/Documents/scenarAIst/node_modules/typesafe-i18n/cli/typesafe-i18n.mjs:22994:3)

Node.js v22.22.1
```

- [x] переписать на TS и переместить во фронтенд.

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

- [x] Фронтенд не должен знать об этапах сборки агента на бекенде. Какое сообщение о статусе он получит, то и выведет.
- [x] Сделать запросы к бекенду асинхронными.

```md
Unexpected `await` inside a loop. sonarqube(typescript:S9382)
```

- [x] Правильно прокинуть пути к `+types/root` для анализатора.

```md
Error: Cannot find module '+types/root' or its corresponding type declarations. ts(2307)
```

- [x] Нужно окно ожидания подключения к бекенду, пока бекенд недоступен. Таймаут запросов подключения постепенно растёт. В окне ожидания должно быть отражено время до повторного подключения + кнопка ручного подключения.

```md
22:02:55 [vite] http proxy error: /api/backend/health
Error: connect ECONNREFUSED 127.0.0.1:8000
at TCPConnectWrap.afterConnect [as oncomplete] (node:net:1631:16)
at TCPConnectWrap.callbackTrampoline (node:internal/async_hooks:130:17) (x12)
```

- [x] Все компоненты и страницы фронтенда не должны знать о своём текущем языке (только тег, чей текст они хотят получить):

```md
import { type Language, tr } from "../i18n/i18n-helper";
```


## Примечания к файловым операциям

Чтение CSV/TXT и JSON выполняется через выбранный пользователем файл на фронтенде. Сохранение в браузерах с File System Access API создаёт резервную копию `.bak` и записывает файл транзакционно. В Firefox, где API выбора каталога недоступен, используется загрузка JSON-файла: браузер не разрешает веб-странице произвольно читать и перезаписывать локальные пути.

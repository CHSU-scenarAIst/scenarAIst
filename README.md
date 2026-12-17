# scenarAIst

Настольное приложение для генерации и редактирования поведенческих инструкций («Сценариев») для персонала. Сценарий представляет собой структурированную последовательность атомарных операций и предназначен, в частности, для VR-тренажёров.

## Возможности

- Генерация и редактирование сценариев с помощью LLM-агента на LangGraph.
- Инструменты агента для добавления, изменения и удаления шагов.
- RAG по локальным документам на базе Qdrant Local.
- Локальные эмбеддинги `deepvk/USER2-small` на CPU или OpenAI-совместимый embedding API.
- Интерфейс PySide6/QML.

Поддерживаются провайдеры чата GigaChat и OpenAI-совместимые API. Для эмбеддингов доступны Sentence Transformers и OpenAI-совместимые API.

## Установка из релиза (Windows x64)

Релиз публикуется как ZIP-архив с Windows-приложением. Устанавливать Python и uv не требуется.

1. Скачайте архив `scenarAIst-v1.0.0-windows-x64.zip` на странице [Releases](https://github.com/CHSU-scenarAIst/scenarAIst/releases).
2. Распакуйте его в каталог, в котором у пользователя есть права на запись. Не размещайте приложение в защищённом системном каталоге.
3. Скопируйте подходящий пример конфигурации в корень распакованного каталога под именем `config.yaml`.
4. Откройте `config.yaml` и укажите ключ API, а при необходимости — адрес API, модель и параметры эмбеддингов.
5. Поместите документы для RAG в `datasets/passports/` или в другой каталог и укажите его в `embeddings.collections[].path`.
6. Запустите `scenarAIst.exe`.

Например, для GigaChat с локальными CPU-эмбеддингами в PowerShell:

```powershell
Copy-Item .\config-examples\config.sentence-transformers.yaml .\config.yaml
notepad .\config.yaml
.\scenarAIst.exe
```

Архив содержит исполняемый файл, необходимые файлы среды Qt, каталог `config-examples/` и обязательный словарь действий `datasets/actions.yaml`. Каталог `datasets/passports/` предназначен для документов пользователя.

При первом использовании локальной модели USER2-small её веса загружаются из Hugging Face. Для этого запуска требуется подключение к интернету; последующие запуски используют локальный кэш модели.

## Примеры конфигурации

Примеры находятся в каталоге [config-examples](config-examples/).

| Файл                                | Назначение                                                           |
| ----------------------------------- | -------------------------------------------------------------------- |
| `config.gigachat.yaml`              | Минимальная конфигурация GigaChat без RAG.                           |
| `config.sentence-transformers.yaml` | GigaChat и локальная USER2-small на CPU; путь к коллекции уже задан. |
| `config.openai.yaml`                | OpenAI-совместимый API для чата и эмбеддингов.                       |

Ключи API в примерах являются заполнителями. Перед запуском замените их на собственные значения. Для OpenAI-совместимого сервиса также проверьте `base_url` и `model`.

Если в `embeddings.collections` указана хотя бы одна коллекция, а `embeddings.provider` не задан, приложение выбирает локальную USER2-small на CPU. Относительные пути в конфигурации разрешаются относительно каталога приложения — рядом с `scenarAIst.exe` в Windows-релизе.

## Данные и RAG

- Документы для поиска размещаются в каталогах, указанных в `embeddings.collections[].path`.
- Поддерживаемые форматы: `.txt`, `.md`, `.csv`, `.docx`, `.pdf`, `.xls`, `.xlsx`.
- Для PDF, DOCX и таблиц используются парсеры Unstructured; их доступность зависит от установленных компонентов и системных зависимостей.
- Символические ссылки и файлы размером более 25 МиБ пропускаются.
- Qdrant Local по умолчанию хранит индекс в `qdrant/`, ответы сохраняются в `responses/`, журнал — в `log-scenarAIst.log`. Эти каталоги создаются рядом с приложением.
- Перед перезаписью сохранённого ответа создаётся резервная копия с расширением `.bak`.
- Существующие базы SQLite автоматически не импортируются: индекс строится из исходных документов заново.

Словарь `datasets/actions.yaml` содержит стандартные действия персонала и используется при формировании схем инструментов агента.

## Параметры запуска

По умолчанию ответы сохраняются в `responses/`. Чтобы отключить автоматическое сохранение:

```powershell
.\scenarAIst.exe --no-write-response
```

Журнал приложения записывается в `log-scenarAIst.log` рядом с исполняемым файлом.

## Разработка

Требуются Python 3.14 или новее и [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/CHSU-scenarAIst/scenarAIst
cd scenarAIst
uv sync --all-extras
```

Для локального запуска скопируйте конфигурацию и запустите приложение:

```sh
cp config-examples/config.sentence-transformers.yaml config.yaml
uv run scenaraist
```

Основные команды разработки:

| Команда                             | Назначение                   |
| ----------------------------------- | ---------------------------- |
| `uv run pytest`                     | Запуск тестов                |
| `uv run ruff check .`               | Проверка стиля и ошибок Ruff |
| `uv run ruff format --check .`      | Проверка форматирования      |
| `uv run mypy`                       | Статическая проверка типов   |
| `uv run pre-commit run --all-files` | Запуск pre-commit            |

### Сборка Windows-приложения

Для локальной сборки требуется Windows x64 и настроенный MSVC C++ toolchain. Параметры сборки хранятся в `[tool.pyside6.deploy]` в `pyproject.toml`.

```powershell
uv lock --upgrade-package pyside6
uv sync --no-dev --group deploy
uv run --no-sync pyside6-deploy --init
uv run --no-sync pyside6-deploy --extra-ignore-dirs .venv,.git,.mypy_cache,.ruff_cache,build,deployment,specs,config-examples,datasets,qdrant,tests
```

Сборка создаёт каталог `build/scenarAIst.dist/`. Команда `--init` генерирует локальный `pysidedeploy.spec` из настроек проекта; этот файл не хранится в репозитории. Публикация ZIP-архива с `config-examples/` и `datasets/` выполняется Release workflow при отправке тега `v*`.

## Структура проекта

```text
.
├── config-examples/       # Примеры пользовательской конфигурации
├── datasets/
│   ├── actions.yaml       # Словарь действий, необходимый приложению
│   └── passports/         # Документы пользователя для RAG
├── specs/                 # Спецификации текущей реализации
├── src/
│   ├── __main__.py        # Точка входа
│   ├── agent/             # LangGraph-агент, модели, инструменты и Qdrant
│   ├── handler.py         # Прикладной обработчик
│   ├── ui/                # PySide6/QML-интерфейс
│   └── utils.py           # Разрешение путей приложения
├── tests/
├── pyproject.toml
└── uv.lock
```

## Спецификации

В [specs/](specs/) находятся описания, восстановленные по текущей реализации. Исходный код и тесты остаются источником истины; спецификации не являются нормативными требованиями к реализации.

```sh
IGNORE_DIRS=$(grep -vE '^\s*#|^\s*$|!' .gitignore | sed 's:/\*$::' | tr '\n' ',' | sed 's/,$//')
uv sync --no-dev --group deploy && uv run --no-sync pyside6-deploy \
 --config-file pysidedeploy.spec \
 --extra-ignore-dirs "$IGNORE_DIRS"
```

extra_args = --noinclude-qt-translations --windows-console-mode=disable --nofollow-import-to=src.agent.embeddings --nofollow-import-to=torch --nofollow-import-to=transformers --nofollow-import-to=sentence_transformers --nofollow-import-to=tokenizers --nofollow-import-to=pytest --nofollow-import-to=mypy --nofollow-import-to=langsmith.testing --include-package=langchain_core --include-data-dir=src/ui/qml=src/ui/qml

```sh
INCLUDE_FLAGS=$(uv run --no-sync python -c "
import tomllib, re
deps = tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies']
skip = {'pyyaml', 'pyside6', 'platformdirs', 'sentence-transformers'}
pkgs = [re.split(r'[<>=!~;\[]', d)[0].strip().lower().replace('-', '_') for d in deps]
print(' '.join(f'--include-package={p}' for p in pkgs if p not in skip))
")

uv run --no-sync pyside6-deploy --config-file pysidedeploy.spec --mode standalone --extra-args="$INCLUDE_FLAGS"
```

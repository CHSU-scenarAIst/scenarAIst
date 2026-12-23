# ScenarAIst

ScenarAIst создаёт структурированные сценарии действий персонала. Сценарий состоит из шагов с исполнителем, целевым объектом и действием. Для генерации можно подключить документы базы знаний.

## Состав проекта

| Каталог | Назначение | Спецификация |
| --- | --- | --- |
| `app/agent/` | Backend, агент, конфигурация и поиск по документам | [SPECS.yaml](app/agent/SPECS.yaml) |
| `app/ui/` | Пользовательский интерфейс | [SPECS.yaml](app/ui/SPECS.yaml) |
| `app/src-tauri/` | Desktop-оболочка | [SPECS.yaml](app/src-tauri/SPECS.yaml) |
| `config-examples/` | Примеры конфигурации backend | [SPECS.yaml](config-examples/SPECS.yaml) |
| `diagrammy/` | Подмодуль с материалами базы знаний | — |
| `actions.yaml` | Словарь стандартизированных действий | [SPECS.yaml](SPECS.yaml) |

Корневая [SPECS.yaml](SPECS.yaml) описывает общие контракты и связи между частями проекта. Спецификации ведутся в формате code-first: они отражают фактическую реализацию и обновляются вместе с её публичными контрактами. Исходный код, конфигурационные схемы и тесты остаются источниками истины.

## Подготовка

Требуются Python версии, указанной в `pyproject.toml`, Node.js версии, указанной в `package.json`, и `uv`. Для desktop-сборки также нужны Rust stable и системные зависимости целевой ОС.

После клонирования репозитория инициализируйте подмодуль с данными:

```sh
git submodule update --init --recursive
```

Установите зависимости:

```sh
uv sync --locked --all-groups
npm ci
```

Скопируйте подходящий пример конфигурации в корень репозитория под именем `config.yaml` и укажите собственные API-ключи. Примеры описаны в [config-examples/README.md](config-examples/README.md). Файл `actions.yaml` уже находится в корне и используется по умолчанию.

## Запуск

Backend и интерфейс запускаются независимо, из корня репозитория, в отдельных терминалах.

Backend:

```sh
uv run scenaraist
```

Интерфейс в браузере:

```sh
npm run dev
```

Адрес backend по умолчанию — `http://127.0.0.1:8000`. Документация HTTP API доступна по адресу `http://127.0.0.1:8000/docs`. В режиме разработки интерфейс проксирует запросы `/api` к backend.

## Проверки и сборка

```sh
npm run typecheck
npm run build
uv run pre-commit run --all-files
uv run pytest --cov=app.agent.src --cov-report=term-missing
```

Для запуска desktop-приложения и сборки установщика используйте команды из [app/src-tauri/README.md](app/src-tauri/README.md).

GitHub Actions:
- `.github/workflows/ci.yml` проверяет Python-код, тесты, интерфейс и desktop-сборку.
- `.github/workflows/release.yml` запускается для тегов `v*`, выполняет CI и публикует установщики для Linux и Windows.

## База знаний

Каталог `diagrammy/` — git submodule с материалами и документами для индексации. Он не включается в этот репозиторий как обычный каталог: после клонирования его нужно получить командой инициализации подмодулей, указанной выше. Примеры конфигурации используют путь `./diagrammy/datasets/passports`.

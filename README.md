# scenarAIst

Приложение для создания и редактирования поведенческих инструкций («сценариев») для персонала. Python-ядро использует LangGraph, инструменты агента и локальное векторное хранилище Qdrant. Пользовательский интерфейс мигрирован на React, TypeScript и Tailwind CSS.

## Структура проекта

| Путь | Назначение |
| --- | --- |
| `app/agent/src/` | Python-ядро и агент |
| `app/agent/tests/` | Тесты Python-ядра |
| `app/ui/` | React-интерфейс |
| `config-examples/` | Примеры конфигурации приложения |
| `datasets/` | Действия персонала и документы для индексации |
| `specs/` | Спецификации проекта |

Конфигурации инструментов Python и React находятся в корне репозитория. `package.json` и `package-lock.json` также расположены в корне; отдельного npm-проекта внутри `app/ui/` нет.

## Python

Требуются Python 3.14 или новее и [uv](https://docs.astral.sh/uv/). Версия Python проекта задаётся в `.python-version`.

Установка зависимостей:

```sh
uv sync --locked --all-groups
```

Проверки:

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
uv run pre-commit run --all-files
```

Для установки Git-хуков:

```sh
uv run pre-commit install
```

## React-интерфейс

Требуются Node.js 24 или новее и npm. Все npm-команды выполняются из корня репозитория. Установка зависимостей:

```sh
npm ci
```

Запуск приложения:

```sh
npm run run:all
```

Команда сначала запускает React dev server и ждёт, пока интерфейс станет доступен по HTTP. Только после этого запускается FastAPI backend. При открытии интерфейса появляется модальное окно прогресса; оно инициирует загрузку конфигурации, обработку коллекций и сборку агента. Backend передаёт текущий этап и прогресс обработки коллекций через Server-Sent Events (SSE).

Для раздельного запуска используются:

```sh
npm run run:back
npm run run:front
```

React dev server проксирует запросы `/api` в FastAPI на `127.0.0.1:8000`. FastAPI поднимает HTTP-сервер без синхронной загрузки модели; загрузка начинается по запросу интерфейса `POST /api/backend/start`. События прогресса доступны через `GET /api/backend/events`. Документация HTTP API доступна по адресу `http://127.0.0.1:8000/docs`.

Проверка типов и production-сборка:

```sh
npm run typecheck
npm run build
```

Статические файлы создаются в `build/client/`. Сборка интерфейса не включает Python-ядро.

Интерфейс отправляет запросы генерации в FastAPI после завершения этапов запуска. Backend загружает конфигурацию `config.yaml`, обрабатывает коллекции и собирает агента по запросу `POST /api/backend/start`; генерация доступна через `POST /api/scenarios/generate`. Проверка готовности доступна через `GET /api/health`.

## Docker

Сборка статического интерфейса в Nginx-контейнер выполняется из корня репозитория:

```sh
docker build -f app/ui/Dockerfile -t scenaraist-ui .
docker run --rm -p 8080:80 scenaraist-ui
```

После запуска статический интерфейс доступен на порту `8080`. Этот Dockerfile собирает и раздаёт только frontend; FastAPI backend в контейнер не включён. Для совместного запуска frontend и backend используйте npm-команды выше.

## Конфигурация и данные

Примеры конфигурации находятся в [config-examples](config-examples/). Скопируйте подходящий пример в каталог приложения под именем `config.yaml` и замените демонстрационные API-ключи.

Документы для поиска размещаются в каталогах, указанных в `embeddings.collections[].path`. Относительные пути конфигурации разрешаются относительно каталога приложения. По умолчанию локальный Qdrant хранит индекс в `qdrant/`, ответы — в `responses/`, журнал — в `log-scenarAIst.log`.

## CI и релизы

GitHub Actions проверяет Python-ядро (Ruff, Mypy, pytest и pre-commit), типы React и production-сборку интерфейса. При отправке тега вида `v*` GitHub Release получает архив `scenaraist-ui-<tag>.zip` со статической клиентской сборкой.

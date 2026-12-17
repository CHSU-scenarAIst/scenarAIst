# scenarAIst

Настольное приложение для генерации и редактирования поведенческих инструкций («Сценариев») для персонала. Python-ядро использует LangGraph, инструменты агента и локальное векторное хранилище Qdrant.

Интерфейс приложения мигрирует на React + TypeScript. В текущей версии он собирается отдельно как статическое SPA и использует локальные заглушки вместо вызовов Python-ядра.

## Интерфейс

React-приложение находится в каталоге [my-react-router-app](my-react-router-app/).

Для локальной разработки требуются Node.js 24 и npm:

```sh
cd my-react-router-app
npm ci
npm run dev
```

Проверка типов и production-сборка:

```sh
npm run typecheck
npm run build
```

Статические файлы размещаются в `my-react-router-app/build/client/`. Сборка не включает серверную часть и не требует запущенного Python-процесса.

**Интеграция с Python-ядром пока отключена.** Реализация в `app/hooks/useBackend.ts` предоставляет заглушки: при запуске задачи интерфейс показывает демонстрационный ответ, не выполняя сетевых запросов и не вызывая агента.

## Python-ядро

Ядро находится в `src/agent/` и `src/handler.py`. Его зависимости и конфигурация управляются через `pyproject.toml` и `uv.lock`.

Требуются Python 3.14 или новее и [uv](https://docs.astral.sh/uv/).

```sh
uv sync --all-groups
```

Основные команды проверки:

| Команда | Назначение |
| --- | --- |
| `uv run pytest` | Запуск тестов |
| `uv run ruff check .` | Проверка стиля и ошибок Ruff |
| `uv run ruff format --check .` | Проверка форматирования |
| `uv run mypy` | Статическая проверка типов |
| `uv run pre-commit run --all-files` | Запуск pre-commit |

## Конфигурация и данные

Примеры конфигурации находятся в каталоге [config-examples](config-examples/).

| Файл | Назначение |
| --- | --- |
| `config.gigachat.yaml` | Минимальная конфигурация GigaChat без RAG |
| `config.sentence-transformers.yaml` | GigaChat и локальная USER2-small на CPU |
| `config.openai.yaml` | OpenAI-совместимый API для чата и эмбеддингов |

Ключи API в примерах являются заполнителями. Перед использованием замените их на собственные значения.

Документы для поиска размещаются в каталогах, указанных в `embeddings.collections[].path`. По умолчанию локальный Qdrant хранит индекс в `qdrant/`, ответы — в `responses/`, журнал — в `log-scenarAIst.log`.

## Релизы

При отправке тега вида `v*` GitHub Actions проверяет Python-ядро и собирает статический интерфейс. В GitHub Release публикуется архив `scenaraist-ui-<tag>.zip`; он содержит только клиентскую сборку интерфейса и не включает Python-ядро.

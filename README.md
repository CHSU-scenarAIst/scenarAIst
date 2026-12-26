# ScenarAIst

ScenarAIst создаёт структурированные сценарии действий персонала. Сценарий состоит из шагов с исполнителем, целевым объектом и действием. Для генерации можно подключить документы базы знаний.

## Технологии

- Backend: Python, FastAPI, LangGraph/LangChain, Pydantic, Qdrant Local.
- Интерфейс: React, TypeScript, React Router, Vite, Tailwind CSS.
- Desktop: Rust, Tauri 2.

## Состав проекта

| Каталог            | Назначение                                         | Спецификация                             |
| ------------------ | -------------------------------------------------- | ---------------------------------------- |
| `app/backend/`     | Backend, агент, конфигурация и поиск по документам | [SPECS.yaml](app/backend/SPECS.yaml)     |
| `app/ui/`          | Пользовательский интерфейс                         | [SPECS.yaml](app/ui/SPECS.yaml)          |
| `app/src-tauri/`   | Desktop-оболочка                                   | [SPECS.yaml](app/src-tauri/SPECS.yaml)   |
| `config-examples/` | Примеры конфигурации backend                       | [SPECS.yaml](config-examples/SPECS.yaml) |
| `diagrammy/`       | Подмодуль с материалами базы знаний                | Материалы и документы для индексации.    |
| `actions.yaml`     | Словарь стандартизированных действий               | [SPECS.yaml](SPECS.yaml)                 |

Корневая [SPECS.yaml](SPECS.yaml) описывает общие контракты и связи между частями проекта. Спецификации ведутся в формате code-first: они отражают фактическую реализацию и обновляются вместе с её публичными контрактами. Исходный код, конфигурационные схемы и тесты остаются источниками истины.

## Подготовка

`diagrammy/` не включается в этот репозиторий как обычный каталог, инициализируйте подмодуль:

```sh
git submodule update --init --recursive
```

Установите зависимости:

```sh
npm run sync
```

Скопируйте подходящий пример конфигурации в корень репозитория под именем `config.yaml` и укажите собственные API-ключи.
Примеры описаны в [config-examples/README.md](config-examples/README.md).
Файл `actions.yaml` уже находится в корне и используется по умолчанию.

## Запуск

Backend и интерфейс запускаются независимо, из корня репозитория, в отдельных терминалах.

Backend:

```sh
npm run back
```

Интерфейс:

```sh
npm run front
```

Адрес backend по умолчанию — `http://127.0.0.1:8000`.
Документация HTTP API доступна по адресу `http://127.0.0.1:8000/docs`.
В режиме разработки интерфейс проксирует запросы `/api` к backend.

## Проверки и сборка

```sh
uv --directory app/backend run pre-commit run --all-files
npm run front:build
```

Для запуска desktop-приложения и сборки установщика используйте команды из [app/src-tauri/README.md](app/src-tauri/README.md).

## Переменные окружения и секреты

| Имя                           | Где используется                | Назначение                                                                                           |
| ----------------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `GITHUB_TOKEN`                | `.github/workflows/release.yml` | Публикация артефактов GitHub Release через tauri-action.                                             |
| `UNSTRUCTURED_DISABLE_NOTICE` | `npm run back`                  | Отключает уведомление библиотеки unstructured.                                                       |
| `TAURI_ENV_PLATFORM`          | `app/ui/hooks/useBackend.ts`    | Признак запуска в Tauri; включает обращение к `http://127.0.0.1:8000`. Задаётся Tauri автоматически. |

GitHub Actions:

- `.github/workflows/ci.yml` проверяет Python-код, тесты, интерфейс и desktop-сборку.
- `.github/workflows/release.yml` запускается для тегов `v*`, выполняет CI и публикует установщики для Linux и Windows.

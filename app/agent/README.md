# Backend

Backend запускается из корня репозитория. Требования к версии Python заданы в `pyproject.toml`.

## Установка

Установите `uv`, затем выполните:

```sh
uv sync --locked --all-groups
```

Перед запуском скопируйте один из файлов `config-examples/` в корень репозитория под именем `config.yaml` и укажите действительные API-ключи. По умолчанию словарь действий загружается из корневого `actions.yaml`.

## Запуск

```sh
uv run scenaraist
```

Команда запускает HTTP-сервер. По умолчанию backend принимает запросы на `127.0.0.1:8000`. Интерактивная документация API доступна по адресу `http://127.0.0.1:8000/docs`.

## Проверки

Все команды выполняются из корня репозитория:

| Команда                                                       | Назначение                          |
| ------------------------------------------------------------- | ----------------------------------- |
| `uv run ruff check app/agent`                                 | Проверка стиля и ошибок Python-кода |
| `uv run mypy app/agent/src app/agent/tests`                   | Проверка типов                      |
| `uv run pytest`                                               | Запуск тестов                       |
| `uv run pytest --cov=app.agent.src --cov-report=term-missing` | Тесты с отчётом покрытия            |
| `uv run pre-commit run --all-files`                           | Запуск всех pre-commit hooks        |
| `uv run ruff format app/agent`                                | Ручное форматирование Python-кода   |

Спецификация публичных контрактов backend и агента находится в [SPECS.yaml](SPECS.yaml).

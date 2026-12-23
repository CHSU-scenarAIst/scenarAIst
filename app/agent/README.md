# agent

```sh
# Установить `uv`
## wget
wget -qO- https://astral.sh/uv/install.sh | sh
## curl
curl -LsSf https://astral.sh/uv/install.sh | sh
## windows
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
###

git clone https://github.com/CHSU-scenarAIst/scenarAIst && cd scenaraist
rm -rf .venv
uv sync
scenaraist      # Запуск с логированием
uv run -m src   # Запуск без логирования
```

```sh
rm -rf .venv
uv sync --dev   # Install development dependencies
```

| Command                      | Description             |
| ---------------------------- | ----------------------- |
| `ruff check --check`         | ...                     |
| `ruff check --fix`           | Lint the codebase       |
| `ruff format`                | Format the codebase     |
| `mypy`                       | Type-check the codebase |
| `pytest`                     | Run tests with coverage |
| `uv tool install pre-commit` | ...                     |

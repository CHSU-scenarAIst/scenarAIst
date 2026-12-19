"""! [AI Note] Все классы здесь в документации это один класс с docstring:
"Конфигурация. Конфигурация работы всей программы."
"""

# TODO проверить логику

from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, SecretStr, field_validator


class AppConfig(BaseModel):
    backend: BackendConfig = Field(description="TODO")
    completion: CompletionConfig = Field(description="Конфигурация модели ИИ чата.")
    embeddings: EmbeddingConfig | None = Field(description="Конфигурация модели ИИ эмбеддингов.")
    actions: dict[str, str] = Field(description="Список стандартизированных Действий персонала.")

    @classmethod
    def from_file(cls, path: str = "config.yaml") -> AppConfig:
        """Загрузить конфиг из YAML-файла."""
        cfg_path = Path(path)
        if not cfg_path.exists():
            raise FileNotFoundError(f"'{cfg_path}' не найдена. Скопируйте пример из `config-examples`.")

        try:
            with cfg_path.open(encoding="utf-8") as f:
                raw = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Некорректный YAML в '{cfg_path}': {e}") from e

        if not isinstance(raw, dict):
            raise ValueError(f"Корень конфигурации '{cfg_path}' должен быть YAML-словарём.")

        if "completion" not in raw:
            raise ValueError("Ошибка конфигурации: 'completion' not found.")

        actions_path = Path("./actions.yaml") if "actions_path" not in raw else Path(raw["completion"])

        try:
            completion = CompletionConfig.model_validate(raw["completion"])
        except Exception as e:
            raise ValueError(f"Ошибка конфигурации 'completion': {e}") from e

        if "backend" in raw:
            try:
                backend = BackendConfig.model_validate(raw["backend"])
            except Exception as e:
                raise ValueError(f"Ошибка конфигурации 'backend': {e}") from e
        else:
            backend = BackendConfig()

        if "embeddings" in raw:
            try:
                embeddings = EmbeddingConfig.model_validate(raw["embeddings"])
            except Exception as e:
                raise ValueError(f"Ошибка конфигурации 'embeddings':\n{e}") from e

        try:
            with actions_path.open(encoding="utf-8") as f:
                # ? потенциальная замена на запрос в БД
                actions = yaml.safe_load(f)
        except FileNotFoundError as e:
            raise FileNotFoundError(f"'{actions_path}' не найден.") from e

        if not isinstance(actions, dict):
            raise ValueError(f"'{actions_path}' должен содержать словарь строк.")

        return cls(
            completion=completion,
            backend=backend,
            embeddings=embeddings or None,
            actions=actions,
        )

    # ! [AI Note] Не_добавлять_в / удалить_из документации
    @field_validator("actions_path")
    @classmethod
    def validate_actions_path(cls, actions_path: Path) -> Path:
        if not actions_path.exists() or not actions_path.is_file():
            raise ValueError(f"`collection.actions_path` не найден: '{actions_path}'.")
        return actions_path


# ! [AI Note] Не_добавлять_в / удалить_из документации
class BackendConfig(BaseModel):
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = Field(default="*")
    log_level: str = Field(default="info")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


class CompletionConfig(BaseModel):
    # ! [AI Note] В документации `provider` тип `str`.
    provider: Providers = Field(description="Провайдер модели ИИ.")
    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    base_url: str | None = Field(default=None, description="Путь API провайдера.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера.")
    model: str | None = Field(default=None, description="Название модели ИИ.")
    temperature: float = Field(default=0.1, ge=0.0, le=1.0, description="Температура выборки токенов.")
    max_tokens: int = Field(default=10000, description="Максимальное число токенов в одном ответе.")
    max_chat_invokes: int = Field(
        default=30, ge=1, le=100, description="Максимальное число вызовов в ответе."
    )
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")
    system_prompt: str = Field(default="You are a helpful assistant.", description="Системный промпт.")


# ! [AI Note] Не_добавлять_в / удалить_из документации `Providers`
class Providers(StrEnum):
    """Перечисление доступных провайдеров LLM."""

    OPENAI = "openai"
    GIGACHAT = "gigachat"
    LOCAL = "local"


class EmbeddingConfig(BaseModel):
    # ! [AI Note] В документации `provider` тип `str`.
    provider: Providers = Field(default=Providers.LOCAL, description="Провайдер эмбеддингов.")
    base_url: str = Field(default="", description="Путь API провайдера LLM эмбеддингов.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера эмбеддингов.")
    model: str = Field(default="", description="Название LLM эмбеддингов.")
    collections: list[CollectionConfig] = Field(
        default_factory=list, description="Конфигурация коллекций документов."
    )
    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    dim: int = Field(default=384, ge=1, description="Размерность вектора эмбеддинга.")
    db_path: Path = Field(default=Path("./qdrant"), description="Путь к векторному хранилищу.")
    batch_size: int = Field(default=4, ge=1, description="Сколько документов обрабатывается за один запрос.")
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")


class CollectionConfig(BaseModel):
    # ! [AI Note] В документации тип `str`.
    path: Path = Field(description="Путь к папке с документами коллекции.")
    top_k: int = Field(default=3, ge=1, description="Сколько наиболее близких чанков возвращать.")
    chunk_size: int = Field(default=512, ge=64, description="Размер участка документа (в символах).")
    chunk_overlap: int = Field(default=64, ge=32, description="Перекрытие участков для сохранения контекста.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации
    @field_validator("path")
    @classmethod
    def validate_collection_path(cls, path: Path) -> Path:
        if not path.is_dir():
            raise ValueError(f"`'{path}' не является каталогом.")
        if not path.exists():
            raise ValueError(f"`'{path}' не найден.")
        return path

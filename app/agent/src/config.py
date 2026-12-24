"""! [AI Note] Все классы отсюда в документации это один класс с docstring:
"Конфигурация. Конфигурация работы всей программы."
"""

from enum import StrEnum
from pathlib import Path
from typing import Any, Self

import yaml
from pydantic import BaseModel, ConfigDict, DirectoryPath, Field, SecretStr, model_validator


# ! [AI Note] Не_добавлять_в / удалить_из документации `__load_actions`
def _load_actions(data: dict[str, Any]) -> Any:
    with Path(data["actions_path"]).open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


class AppConfig(BaseModel):
    host: str = "127.0.0.1"
    """Адрес принимаемых запросов."""

    port: int = Field(default=8000, ge=1, le=65535)
    """Порт принимаемых запросов."""

    cors_origins: str = "*"
    """TODO"""

    log_level: str = "info"
    """Уровень логирования."""

    completion: CompletionConfig
    """Конфигурация модели ИИ для ответов."""

    embeddings: EmbeddingConfig | None = None
    """Конфигурация модели ИИ эмбеддингов."""

    actions_path: Path = Path("./actions.yaml")
    """Путь до Действий персонала."""

    actions: dict[str, str] = Field(default_factory=_load_actions, min_length=1, exclude=True)
    """Список стандартизированных Действий персонала."""

    @classmethod
    def from_file(cls, path: str | Path = "config.yaml") -> Self:
        """Загрузить конфигурацию программы из файла."""
        with Path(path).open(encoding="utf-8") as stream:
            raw = yaml.safe_load(stream)
        return cls.model_validate(raw)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации
    model_config = ConfigDict(use_attribute_docstrings=True, validate_default=True)

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


# ! [AI Note] Не_добавлять_в / удалить_из документации `Providers`
class Providers(StrEnum):
    """Перечисление доступных провайдеров LLM."""

    OPENAI = "openai"
    GIGACHAT = "gigachat"
    LOCAL = "local"


class CompletionConfig(BaseModel):
    provider: Providers
    "Провайдер модели ИИ."

    verify_ssl_certs: bool = True
    """Проверять ли SSL-сертификаты."""

    base_url: str | None = None
    """Путь API провайдера модели ИИ."""

    api_key: SecretStr = SecretStr("api_key")
    """Ключ API провайдера модели ИИ."""

    model: str | None = None
    """Название модели ИИ."""

    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    """Температура выборки токенов модели ИИ."""

    max_tokens: int = 10000
    """Максимальное число токенов в одном ответе от модели ИИ."""

    max_chat_invokes: int = Field(default=30, ge=1, le=100)
    """Максимальное число вызовов модели ИИ."""

    timeout: int = 30
    """Время ожидания ответа от модели ИИ, в секундах."""

    system_prompt: str = "You are a helpful assistant."
    """Начальная установка модели ИИ."""

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации
    model_config = ConfigDict(use_attribute_docstrings=True)


class EmbeddingConfig(BaseModel):
    provider: Providers = Providers.LOCAL
    "Провайдер эмбеддингов."

    base_url: str = ""
    """Путь API провайдера модели ИИ эмбеддингов."""

    api_key: SecretStr = SecretStr("api_key")
    """Ключ API провайдера модели ИИ эмбеддингов."""

    model: str = ""
    """Название модели ИИ эмбеддингов."""

    collections: list[CollectionConfig] = []
    """Конфигурация базы знаний документов."""

    verify_ssl_certs: bool = True
    """Проверять ли SSL-сертификаты."""

    dim: int = Field(default=384, ge=1)
    """Размерность вектора эмбеддинга."""

    db_path: DirectoryPath = DirectoryPath("./qdrant")
    """Путь к выходному векторному хранилищу."""

    batch_size: int = Field(default=4, ge=1)
    """Сколько документов обрабатывается за один запрос."""

    timeout: int = 30
    """Время ожидания ответа от модели ИИ эмбеддингов, в секундах."""

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации
    model_config = ConfigDict(use_attribute_docstrings=True)


class CollectionConfig(BaseModel):
    # ! [AI Note] В документации тип `str`.
    path: DirectoryPath
    "Путь к папке с документами коллекции."

    top_k: int = Field(default=3, ge=1)
    """Сколько наиболее близких чанков возвращать."""

    chunk_size: int = Field(default=512, ge=64)
    """Размер участка документа (в символах)."""

    chunk_overlap: int = Field(default=64, ge=32)
    """Перекрытие участков для сохранения контекста."""

    # ! [AI Note] Не_добавлять_в / удалить_из документации `_validate_collection_path`
    model_config = ConfigDict(use_attribute_docstrings=True)

    @model_validator(mode="after")
    def _validate_chunk_overlap(self) -> Self:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("{chunk_overlap} должен быть меньше {chunk_size}.")
        return self

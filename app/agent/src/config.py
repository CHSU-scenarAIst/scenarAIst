"""! [AI Note] Все классы отсюда в документации это один класс с docstring:
"Конфигурация. Конфигурация работы всей программы."
"""

from enum import StrEnum
from typing import Any, Self

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    DirectoryPath,
    Field,
    FilePath,
    SecretStr,
    TypeAdapter,
    model_validator,
)


class AppConfig(BaseModel):
    host: str = Field(default="127.0.0.1")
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

    actions_path: FilePath = FilePath("./actions.yaml")
    """Путь до Действий персонала."""

    actions: dict[str, str] = Field(default_factory=dict, exclude=True)
    """Список стандартизированных Действий персонала."""

    @classmethod
    def from_file(cls, path: str = "config.yaml") -> Self:
        """Загрузить конфигурацию программы из файла."""
        cfg_path = FilePath(path)
        raw = cls.__load_yaml(cfg_path)
        return cls.model_validate(raw)

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    model_config = ConfigDict(
        use_attribute_docstrings=True,
        validate_default=True,
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def load_actions(self) -> Self:
        if "actions" not in self.model_fields_set:
            raw = self.__load_yaml(self.actions_path)
            self.actions = TypeAdapter(dict[str, str]).validate_python(raw)
        if not self.actions:
            raise ValueError("Список Действий персонала не может быть пустым.")
        return self

    @staticmethod
    def __load_yaml(path: FilePath) -> Any:
        with path.open(encoding="utf-8") as stream:
            return yaml.safe_load(stream)


# ! [AI Note] Не_добавлять_в / удалить_из документации `Providers`
class Providers(StrEnum):
    """Перечисление доступных провайдеров LLM."""

    OPENAI = "openai"
    GIGACHAT = "gigachat"
    LOCAL = "local"


class CompletionConfig(BaseModel):
    # ! [AI Note] В документации `Providers` тип `str`.
    provider: Providers = Field(description="Провайдер модели ИИ.")
    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    base_url: str | None = Field(default=None, description="Путь API провайдера.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера.")
    model: str | None = Field(default=None, description="Название модели ИИ.")
    temperature: float = Field(default=0.1, ge=0.0, le=1.0, description="Температура выборки токенов.")
    max_tokens: int = Field(default=10000, description="Максимальное число токенов в одном ответе.")
    max_chat_invokes: int = Field(default=30, ge=1, le=100, description="Максимальное число вызовов.")
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")
    system_prompt: str = Field(default="You are a helpful assistant.", description="Системный промпт.")


class EmbeddingConfig(BaseModel):
    # ! [AI Note] В документации `Providers` тип `str`.
    provider: Providers = Field(default=Providers.LOCAL, description="Провайдер эмбеддингов.")
    base_url: str = Field(default="", description="Путь API провайдера LLM эмбеддингов.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера эмбеддингов.")
    model: str = Field(default="", description="Название LLM эмбеддингов.")
    collections: list[CollectionConfig] = Field(default_factory=list, description="Конфигурация документов.")
    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    dim: int = Field(default=384, ge=1, description="Размерность вектора эмбеддинга.")
    db_path: DirectoryPath = Field(
        default=DirectoryPath("./qdrant"),
        description="Путь к векторному хранилищу.",
    )
    batch_size: int = Field(default=4, ge=1, description="Сколько документов обрабатывается за один запрос.")
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")


class CollectionConfig(BaseModel):
    # ! [AI Note] В документации тип `str`.
    path: DirectoryPath = Field(description="Путь к папке с документами коллекции.")
    top_k: int = Field(default=3, ge=1, description="Сколько наиболее близких чанков возвращать.")
    chunk_size: int = Field(default=512, ge=64, description="Размер участка документа (в символах).")
    chunk_overlap: int = Field(default=64, ge=32, description="Перекрытие участков для сохранения контекста.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации `_validate_collection_path`

    @model_validator(mode="after")
    def _validate_chunk_overlap(self) -> Self:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("{chunk_overlap} должен быть меньше {chunk_size}.")
        return self

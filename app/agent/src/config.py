"""! [AI Note] Все классы отсюда в документации это один класс с docstring:
"Конфигурация. Конфигурация работы всей программы."
"""

from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

DEFAULT_ACTIONS_PATH = Path("./actions.yaml")


class AppConfig(BaseModel):
    backend: BackendConfig
    completion: CompletionConfig = Field(description="Конфигурация модели ИИ для ответов.")
    embeddings: EmbeddingConfig | None = Field(
        default=None,
        description="Конфигурация модели ИИ эмбеддингов.",
    )
    actions: dict[str, str] = Field(description="Список стандартизированных Действий персонала.")

    @classmethod
    def from_file(cls, path: str = "config.yaml") -> AppConfig:
        """Загрузить конфигурацию программы из файла."""
        cfg_path = Path(path)
        if not cfg_path.is_file():
            raise FileNotFoundError(f"'{cfg_path}' не найден. Скопируйте пример из `config-examples`.")

        raw = AppConfig.__load_yaml(cfg_path)
        if not isinstance(raw, dict):
            raise ValueError(f"Конфигурация '{cfg_path}' должна быть словарём YAML.")

        completion = AppConfig.__validate_section(raw, "completion", CompletionConfig)
        backend = AppConfig.__validate_section(raw, "backend", BackendConfig, default=BackendConfig())
        raw_embeddings = raw.get("embeddings")
        embeddings = EmbeddingConfig.model_validate(raw_embeddings) if raw_embeddings is not None else None
        actions_path = AppConfig.__resolve_actions_path(raw)

        return cls(
            completion=completion,
            backend=backend,
            embeddings=embeddings,
            actions=AppConfig.__load_actions(actions_path),
        )

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    @staticmethod
    def __load_yaml(path: Path) -> object:
        """Прочитать YAML-документ из файла."""
        with path.open(encoding="utf-8") as stream:
            return yaml.safe_load(stream)

    @staticmethod
    def __validate_section[T: BaseModel](
        raw: dict[str, object],
        name: str,
        model: type[T],
        *,
        default: T | None = None,
    ) -> T:
        """Прочитать и проверить одну секцию конфигурации."""
        if name not in raw:
            if default is None:
                raise ValueError(f"Ошибка конфигурации: '{name}' not found.")
            return default

        return model.model_validate(raw[name])

    @staticmethod
    def __resolve_actions_path(raw: dict[str, object]) -> Path:
        """Вернуть путь к файлу Действий персонала."""
        configured = raw.get("actions_path")
        if configured is None:
            return DEFAULT_ACTIONS_PATH
        if not isinstance(configured, str) or not configured.strip():
            raise ValueError("Ошибка конфигурации: 'actions_path' должен быть непустой строкой.")
        return Path(configured)

    @staticmethod
    def __load_actions(path: Path) -> dict[str, str]:
        """Прочитать и проверить файл Действий персонала."""
        # ? потенциальная замена на запрос в БД
        if not path.is_file():
            raise FileNotFoundError(f"'{path}' не найден. Укажите 'actions_path' в конфигурации.")

        raw = AppConfig.__load_yaml(path)
        if not isinstance(raw, dict) or not raw:
            raise ValueError(f"Файл действий '{path}' должен содержать непустой YAML-словарь.")

        return {str(key): str(value) for key, value in raw.items()}


class BackendConfig(BaseModel):
    host: str = Field(default="127.0.0.1", description="Адрес принимаемых запросов.")
    port: int = Field(default=8000, ge=1, le=65535, description="Порт принимаемых запросов.")
    cors_origins: str = Field(default="*", description="TODO")
    log_level: str = Field(default="info", description="Уровень логирования.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации `cors_origins_list`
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
    db_path: Path = Field(default=Path("./qdrant"), description="Путь к векторному хранилищу.")
    batch_size: int = Field(default=4, ge=1, description="Сколько документов обрабатывается за один запрос.")
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")


class CollectionConfig(BaseModel):
    # ! [AI Note] В документации тип `str`.
    path: Path = Field(description="Путь к папке с документами коллекции.")
    top_k: int = Field(default=3, ge=1, description="Сколько наиболее близких чанков возвращать.")
    chunk_size: int = Field(default=512, ge=64, description="Размер участка документа (в символах).")
    chunk_overlap: int = Field(default=64, ge=32, description="Перекрытие участков для сохранения контекста.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации `_validate_collection_path`
    @field_validator("path")
    @classmethod
    def validate_path(cls, path: Path) -> Path:
        if not path.is_dir():
            raise ValueError(f"Каталог коллекции не найден: '{path}'.")
        return path

    @model_validator(mode="after")
    def _validate_chunk_overlap(self) -> CollectionConfig:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"chunk_overlap ({self.chunk_overlap}) должен быть меньше chunk_size ({self.chunk_size})."
            )
        return self

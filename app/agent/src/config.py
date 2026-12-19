"""Конфигурация FastAPI-бэкенда через переменные окружения."""

# TODO проверить логику

from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, SecretStr, field_validator


class Providers(StrEnum):
    """Перечисление доступных провайдеров LLM."""

    OPENAI = "openai"
    GIGACHAT = "gigachat"
    LOCAL = "local"


# ! [AI Note] `CompletionConfig`, `EmbeddingConfig` и `CollectionConfig` в документации это
# ! один класс с docstring """.Конфигурация. Конфигурация работы программы и МоделиИИ."""
class CompletionConfig(BaseModel):
    """Конфигурация 1/3. Конфигурация LLM генерации."""

    # ! [AI Note] В документации `provider` тип `str`.
    provider: Providers = Field(description="Провайдер LLM.")

    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    base_url: str | None = Field(default=None, description="Путь API провайдера.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера.")
    model: str | None = Field(default=None, description="Название LLM чата.")
    temperature: float = Field(default=0.1, description="Температура выборки токенов (0..1).")
    max_tokens: int = Field(default=10000, description="Максимальное число токенов в одном ответе агента.")
    max_invokes: int = Field(
        default=30,
        ge=1,
        le=100,
        description="Максимальное число вызовов в одном ответе агента (1–100).",
    )
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")
    system_prompt: str = Field(default="You are a helpful assistant.", description="Системный промпт.")
    actions_path: Path = Field(
        default=Path("./datasets/actions.yaml"), description="Путь к Действиям персонала."
    )


class CollectionConfig(BaseModel):
    """Конфигурация 3/3. Конфигурация одной коллекции документов для векторного поиска."""

    # ! [AI Note] В документации тип `str`.
    path: Path = Field(description="Путь к папке с документами коллекции.")
    top_k: int = Field(default=3, ge=1, description="Сколько наиболее близких чанков возвращать.")
    chunk_size: int = Field(default=512, ge=1, description="Размер чанка (в символах).")
    chunk_overlap: int = Field(default=64, ge=0, description="Перекрытие чанков для сохранения контекста.")

    # ! [AI Note] Не_добавлять_в / удалить_из документации
    @field_validator("path")
    @classmethod
    def validate_collection_path(cls, path: Path) -> Path:
        if not path.exists():
            raise ValueError(f"`embeddings.collections[].path` в 'config.yaml' не найден: '{path}'.")
        if not path.is_dir():
            raise ValueError(f"`embeddings.collections[].path` не является каталогом: '{path}'.")
        return path


class EmbeddingConfig(BaseModel):
    """Конфигурация 2/3. Конфигурация LLM эмбеддингов и векторного хранилища."""

    # ! [AI Note] В документации `provider` тип `str`.
    provider: Providers = Field(default=Providers.LOCAL, description="Провайдер эмбеддингов.")
    base_url: str | None = Field(default=None, description="Путь API провайдера LLM эмбеддингов.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера эмбеддингов.")
    model: str | None = Field(default=None, description="Название LLM эмбеддингов.")
    collections: list[CollectionConfig] = Field(default_factory=list, description="Список путей к папкам.")
    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    dim: int = Field(default=384, ge=1, description="Размерность вектора эмбеддинга.")
    db_path: Path = Field(default=Path("./qdrant"), description="Путь к векторному хранилищу.")
    batch_size: int = Field(default=4, ge=1, description="Сколько документов обрабатывается за один запрос.")
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")


class BackendConfig(BaseModel):
    """Конфигурация REST API-бэкенда."""

    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = Field(default="*")
    log_level: str = Field(default="info")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


class AppConfig(BaseModel):
    """Единый конфиг приложения: бэкенд + LLM + эмбеддинги."""

    backend: BackendConfig = Field(description="TODO")
    completion: CompletionConfig = Field(description="Конфигурация модели ИИ генерации.")
    embeddings: EmbeddingConfig | None = Field(description="Конфигурация модели ИИ эмбеддингов.")
    actions: dict[str, str] = Field(description="Список стандартизированных действий сотрудников.")

    @classmethod
    def from_file(cls, path: str) -> AppConfig:
        """Загрузить конфиг из YAML-файла."""
        cfg_path = Path(path)
        if not cfg_path.exists():
            raise FileNotFoundError(
                f"Конфигурация не найдена: '{cfg_path}'."
                " Скопируйте подходящий пример из каталога `config-examples` в файл `config.yaml`."
            )

        try:
            raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise ValueError(f"Некорректный YAML в '{cfg_path}': {e}") from e

        if not isinstance(raw, dict):
            raise ValueError(f"Корень конфигурации '{cfg_path}' должен быть YAML-словарём.")

        if "completion" not in raw:
            raise ValueError("Ошибка конфигурации: 'completion'.")

        try:
            completion = CompletionConfig.model_validate(raw["completion"])
        except Exception as e:
            raise ValueError(f"Ошибка конфигурации 'completion':\n{e}") from e

        backend = BackendConfig.model_validate(raw["backend"]) if "backend" in raw else BackendConfig()
        if "embeddings" in raw:
            try:
                embeddings = EmbeddingConfig.model_validate(raw["embeddings"])
            except Exception as e:
                raise ValueError(f"Ошибка конфигурации 'embeddings':\n{e}") from e

        try:
            # ? потенциальная замена на запрос в БД
            actions = yaml.safe_load(completion.actions_path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise FileNotFoundError(f"Файл действий не найден: '{completion.actions_path}'.") from e

        if not isinstance(actions, dict):
            raise ValueError(f"'{completion.actions_path}' должен содержать словарь строк.")

        return cls(
            completion=completion,
            backend=backend,
            embeddings=embeddings or None,
            actions=actions,
        )

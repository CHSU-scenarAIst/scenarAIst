"""Сборщики LLM разных провайдеров.
- Настройка работы программы через конфигурационный файл (Completion, Embedding).
"""

import logging
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol, Self

import yaml
from langchain_gigachat import GigaChat
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from pydantic import BaseModel, Field, SecretStr, model_validator

from src.agent.embeddings import DEFAULT_SENTENCE_TRANSFORMER_MODEL, SentenceTransformerEmbeddings
from src.agent.vec_db import CollectionConfig, ProgressCallback, VectorStoreBuilder
from src.app_paths import resolve_application_path

if TYPE_CHECKING:
    from langchain.chat_models import BaseChatModel
    from langchain.embeddings import Embeddings
    from langchain_core.retrievers import BaseRetriever

LOGGER = logging.getLogger(__name__)


class AgentModelBuilder:
    """Сборщик модели ИИ и обработчиков эмбеддингов."""

    def __init__(self, progress_callback: ProgressCallback | None = None) -> None:
        self.progress_callback = progress_callback
        cfg_path = resolve_application_path("config.yaml")
        try:
            with cfg_path.open(encoding="utf-8") as f:
                raw_cfg = yaml.safe_load(f)
        except FileNotFoundError as e:
            raise FileNotFoundError(
                f"Конфигурация не найдена: '{cfg_path}': "
                "`cp examples/config.sentence-transformers.yaml config.yaml`"
            ) from e
        except yaml.YAMLError as e:
            raise ValueError(f"Некорректный YAML в '{cfg_path}': {e}") from e

        if not isinstance(raw_cfg, dict):
            raise ValueError(f"Корень конфигурации '{cfg_path}' должен быть YAML-словарём.")

        try:
            # * Объект конфигурации модели генерации.
            self.chat_cfg = CompletionConfig.model_validate(raw_cfg["completion"])
        except Exception as e:
            raise ValueError(f"Ошибка конфигурации модели генерации ('completion'):\n{e}") from e

        actions_path = resolve_application_path(self.chat_cfg.actions_path)
        try:
            with actions_path.open(encoding="utf-8") as f:
                actions_data = yaml.safe_load(f)
        except FileNotFoundError as e:
            raise FileNotFoundError(f"Файл действий не найден: '{actions_path}'.") from e
        except yaml.YAMLError as e:
            raise ValueError(f"Некорректный YAML в '{actions_path}': {e}") from e

        if (
            not isinstance(actions_data, dict)
            or not actions_data
            or not all(isinstance(key, str) and isinstance(value, str) for key, value in actions_data.items())
        ):
            raise ValueError(f"Файл действий '{actions_path}' должен содержать непустой словарь строк.")

        # * Список стандартизированных действий сотрудников.
        self.actions_data: dict[str, str] = actions_data
        # * Объект конфигурации модели эмбеддингов.
        self.embed_cfg: EmbeddingConfig | None = None
        # * Векторное хранилище эмбеддингов
        self.vector_store: VectorStoreBuilder | None = None
        # * Обработчики эмбеддингов
        self.retrievers: list[BaseRetriever] = []
        if raw_cfg.get("embeddings") is not None:
            try:
                self.embed_cfg = EmbeddingConfig.model_validate(raw_cfg["embeddings"])
            except Exception as e:
                raise ValueError(f"Ошибка конфигурации модели эмбеддингов ('embeddings'):\n{e}") from e

    def build(self) -> Self:
        """Собрать ИИ-модель."""
        if (name := self.chat_cfg.provider.strip().lower()) not in CHAT_FACTORIES:
            raise TypeError(f"Ошибка загрузки 'completion' -> 'provider': '{name}'.")

        # * ИИ-модель генерации.
        self.chat = CHAT_FACTORIES[name](self.chat_cfg)
        self.retrievers.clear()
        if self.embed_cfg and self.embed_cfg.collections:
            if (name := self.embed_cfg.provider.strip().lower()) not in EMBEDDING_FACTORIES:
                raise TypeError(f"Ошибка загрузки 'embeddings' -> 'provider': '{name}'.")
            embeddings = EMBEDDING_FACTORIES[name](self.embed_cfg)
            embedding_id = "|".join(
                (
                    self.embed_cfg.provider.value,
                    self.embed_cfg.base_url or "",
                    self.embed_cfg.resolved_model,
                    str(self.embed_cfg.dim),
                )
            )
            db = VectorStoreBuilder(
                self.embed_cfg.resolve_storage_path(),
                self.embed_cfg.dim,
                embedding_id,
                progress_callback=self.progress_callback,
            )
            db.build(embeddings, self.embed_cfg.collections)
            self.vector_store = db
            self.retrievers = db.retrievers
        return self


# ! [AI Note] Не_добавлять_в / удалить_из документации этот класс
class Providers(StrEnum):
    """Перечисление доступных провайдеров LLM."""

    OPENAI = "openai"
    GIGACHAT = "gigachat"
    SENTENCE_TRANSFORMERS = "sentence-transformers"


TRANSFORMER_PROVIDERS = {Providers.SENTENCE_TRANSFORMERS}


# ! [AI Note] `CompletionConfig`, `EmbeddingConfig` и `CollectionConfig` в документации это
# ! один класс """.Конфигурация. Конфигурация работы программы и МоделиИИ."""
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
    actions_path: str = Field(default="./datasets/actions.yaml", description="Путь к Действиям персонала.")


class EmbeddingConfig(BaseModel):
    """Конфигурация 2/3. Конфигурация LLM эмбеддингов и векторного хранилища."""

    # ! [AI Note] В документации `provider` тип `str`.
    provider: Providers = Field(description="Провайдер эмбеддингов.")

    base_url: str | None = Field(default=None, description="Путь API провайдера LLM эмбеддингов.")
    # ! [AI Note] В документации `api_key` тип `str`.
    api_key: SecretStr = Field(default=SecretStr("api_key"), description="Ключ API провайдера эмбеддингов.")
    model: str | None = Field(default=None, description="Название LLM эмбеддингов.")
    collections: list[CollectionConfig] = Field(default_factory=list, description="Список путей к папкам.")
    verify_ssl_certs: bool = Field(default=True, description="Проверять ли SSL-сертификаты.")
    dim: int = Field(default=1024, ge=1, description="Размерность вектора эмбеддинга.")
    db_path: Path = Field(default=Path("./qdrant"), description="Путь к векторному хранилищу.")
    batch_size: int = Field(default=4, ge=1, description="Сколько документов обрабатывается за один запрос.")
    timeout: int = Field(default=30, description="Время ожидания ответа от запроса к API, в секундах.")

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    @model_validator(mode="before")
    @classmethod
    def set_default_provider_for_collections(cls, values: Any) -> Any:
        """Use the local CPU model when collections are configured without a provider."""
        if not isinstance(values, dict):
            return values

        values = {**values}
        if values.get("provider") is None and values.get("collections"):
            values["provider"] = Providers.SENTENCE_TRANSFORMERS

        if values.get("provider") in TRANSFORMER_PROVIDERS:
            values.setdefault("dim", 384)

        return values

    def resolve_storage_path(self) -> Path:
        """Resolve relative storage paths under the user's application data directory."""
        return resolve_application_path(self.db_path)

    @property
    def resolved_model(self) -> str:
        """Return the configured model or the local USER2-small default."""
        if self.model:
            return self.model
        if self.provider in TRANSFORMER_PROVIDERS:
            return DEFAULT_SENTENCE_TRANSFORMER_MODEL
        return ""


# ! [AI Note] Секция не_добавлять_в / удалить_из документации


class ICreateChat(Protocol):
    """Интерфейс фабрики для создания моделей чата."""

    def __call__(self, cfg: CompletionConfig) -> BaseChatModel: ...


class ICreateEmbeddings(Protocol):
    """Интерфейс фабрики для создания моделей эмбеддингов."""

    def __call__(self, cfg: EmbeddingConfig) -> Embeddings: ...


def _create_openai_compatible_chat(cfg: CompletionConfig) -> BaseChatModel:
    return ChatOpenAI(
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        model=cfg.model or "",
        temperature=cfg.temperature,
        max_completion_tokens=cfg.max_tokens,
        timeout=cfg.timeout,
    )


def _create_gigachat_chat(cfg: CompletionConfig) -> BaseChatModel:
    return GigaChat(
        credentials=cfg.api_key.get_secret_value(),
        model=cfg.model or "GigaChat-2",
        verify_ssl_certs=cfg.verify_ssl_certs,
        max_tokens=cfg.max_tokens,
        timeout=cfg.timeout,
    )


def _create_openai_embeddings(cfg: EmbeddingConfig) -> Embeddings:
    return OpenAIEmbeddings(
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        model=cfg.resolved_model,
        dimensions=cfg.dim,
        chunk_size=cfg.batch_size,
        timeout=cfg.timeout,
    )


def _create_sentence_transformer_embeddings(cfg: EmbeddingConfig) -> Embeddings:
    """Create local CPU embeddings using the configured Sentence Transformers model."""
    return SentenceTransformerEmbeddings(
        model_name=cfg.resolved_model,
        dimensions=cfg.dim,
        batch_size=cfg.batch_size,
    )


"""Машина состояний чата в функциональном стиле."""
CHAT_FACTORIES: dict[str, ICreateChat] = {
    Providers.OPENAI.value: _create_openai_compatible_chat,
    Providers.GIGACHAT.value: _create_gigachat_chat,
}

"""Машина состояний эмбеддингов в функциональном стиле."""
EMBEDDING_FACTORIES: dict[str, ICreateEmbeddings] = {
    Providers.OPENAI.value: _create_openai_embeddings,
    Providers.SENTENCE_TRANSFORMERS.value: _create_sentence_transformer_embeddings,
}

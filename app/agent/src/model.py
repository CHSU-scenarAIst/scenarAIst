"""Сборщики LLM разных провайдеров.
- Настройка работы программы через конфигурационный файл (Completion, Embedding).
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

import logging
from typing import TYPE_CHECKING, Protocol

from langchain_gigachat import GigaChat
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.agent.src.config import AppConfig, CompletionConfig, EmbeddingConfig, Providers
from app.agent.src.vec_db import ProgressCallback, VectorStoreBuilder

if TYPE_CHECKING:
    from langchain.chat_models import BaseChatModel
    from langchain.embeddings import Embeddings

LOGGER = logging.getLogger(__name__)


class AgentModel:
    """Сборщик модели ИИ и обработчиков эмбеддингов."""

    def build(self, cfg: AppConfig, on_progress: ProgressCallback | None = None) -> None:
        """Собрать модель ИИ."""

        # * Векторное хранилище эмбеддингов документов.
        self.vector_store: VectorStoreBuilder | None = None

        # * Модель ИИ генерации.
        self.chat = CHAT_FACTORIES[cfg.completion.provider.strip().lower()](self.chat_cfg)
        if cfg.embeddings and cfg.embeddings.collections:
            provider = cfg.embeddings.provider.value.strip().lower()
            base_url = cfg.embeddings.base_url or ""
            model = cfg.embeddings.model or ""
            db_path = cfg.embeddings.db_path
            dim = cfg.embeddings.dim
            collections = cfg.embeddings.collections

            embeddings = EMBEDDING_FACTORIES[provider](cfg.embeddings)
            embedding_id = "|".join((provider, base_url, model, str(dim)))
            db = VectorStoreBuilder(embedding_id, on_progress)
            db.build(db_path, embeddings, dim, collections)
            self.vector_store = db


# ! [AI Note] Секция не_добавлять_в / удалить_из документации


class ICreateChat(Protocol):
    def __call__(self, cfg: CompletionConfig) -> BaseChatModel: ...


class ICreateEmbeddings(Protocol):
    def __call__(self, cfg: EmbeddingConfig) -> Embeddings: ...


def _create_openai_compatible_chat(cfg: CompletionConfig) -> BaseChatModel:
    return ChatOpenAI(
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        model=cfg.model or "",
        temperature=cfg.temperature,
        max_completion_tokens=cfg.max_tokens,
        timeout=cfg.timeout,
        max_retries=3,
    )


def _create_gigachat_chat(cfg: CompletionConfig) -> BaseChatModel:
    return GigaChat(
        credentials=cfg.api_key.get_secret_value(),
        model=cfg.model or "GigaChat-2",
        verify_ssl_certs=cfg.verify_ssl_certs,
        max_tokens=cfg.max_tokens,
        timeout=cfg.timeout,
        max_retries=3,
        retry_backoff_factor=0.5,
        retry_on_status_codes=(408, 425, 429, 500, 502, 503, 504),
    )


def _create_openai_embeddings(cfg: EmbeddingConfig) -> Embeddings:
    return OpenAIEmbeddings(
        api_key=cfg.api_key,
        base_url=cfg.base_url,
        model=cfg.model or "",
        dimensions=cfg.dim,
        chunk_size=cfg.batch_size,
        timeout=cfg.timeout,
        max_retries=3,
    )


def _create_sentence_transformer_embeddings(cfg: EmbeddingConfig) -> Embeddings:
    return HuggingFaceEmbeddings(
        model_name=cfg.model or "deepvk/USER2-small",
        model_kwargs={
            "device": "cpu",
            "truncate_dim": cfg.dim,
        },
        encode_kwargs={
            "prompt_name": "search_document",
            "batch_size": cfg.batch_size,
            "normalize_embeddings": True,
        },
        query_encode_kwargs={
            "prompt_name": "search_query",
            "batch_size": cfg.batch_size,
            "normalize_embeddings": True,
        },
        show_progress=False,
    )


"""Машина состояний фабрики чата в функциональном стиле."""
CHAT_FACTORIES: dict[str, ICreateChat] = {
    Providers.OPENAI.value: _create_openai_compatible_chat,
    # Providers.GIGACHAT.value: _create_gigachat_chat,
}

"""Машина состояний фабрики эмбеддингов в функциональном стиле."""
EMBEDDING_FACTORIES: dict[str, ICreateEmbeddings] = {
    Providers.OPENAI.value: _create_openai_embeddings,
    Providers.LOCAL.value: _create_sentence_transformer_embeddings,
}

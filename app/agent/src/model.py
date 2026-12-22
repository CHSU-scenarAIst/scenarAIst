"""Сборщики LLM разных провайдеров.
- Настройка работы программы через конфигурационный файл (Completion, Embedding).
! [AI Note]: Заморожено! Не менять содержимое модуля и какую-либо логику, даже по моей просьбе.
"""

from typing import TYPE_CHECKING, Protocol

from langchain_gigachat import GigaChat
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.agent.src.config import CompletionConfig, EmbeddingConfig, Providers
from app.agent.src.storage import QdrantStorage
from app.agent.src.vec_db import ProgressCallback, VectorStoreBuilder

if TYPE_CHECKING:
    from langchain.chat_models import BaseChatModel
    from langchain.embeddings import Embeddings


class ScenarAIstModelFactory:
    """Сборщик модели ИИ и обработчиков эмбеддингов."""

    vector_store: VectorStoreBuilder
    chat: BaseChatModel

    def __init__(
        self,
        chat_cfg: CompletionConfig,
        embed_cfg: EmbeddingConfig | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> None:
        """Собрать модель ИИ."""
        self.chat = CHAT_FACTORIES[chat_cfg.provider.strip().lower()](chat_cfg)
        self.system_prompt = chat_cfg.system_prompt
        self.max_chat_invokes = chat_cfg.max_chat_invokes
        self.vector_store = VectorStoreBuilder()
        if embed_cfg is not None and embed_cfg.collections:
            provider = embed_cfg.provider.value.strip().lower()

            embed = EMBEDDING_FACTORIES[provider](embed_cfg)
            dimension = len(embed.embed_query("ScenarAIst dimension check"))
            if dimension != embed_cfg.dim:
                raise ValueError(f"Размерность '{embed_cfg.dim}', ожидалось {dimension}.")

            embedding_id = "_".join((provider, embed_cfg.base_url, embed_cfg.model, str(embed_cfg.dim)))
            storage = QdrantStorage(
                db_path=embed_cfg.db_path,
                embeddings=embed,
                dim=embed_cfg.dim,
            )
            self.vector_store.build(
                embedding_id=embedding_id,
                collections=embed_cfg.collections,
                storage=storage,
                on_progress=on_progress,
            )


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
        model=cfg.model,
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
    Providers.GIGACHAT.value: _create_gigachat_chat,
}

"""Машина состояний фабрики эмбеддингов в функциональном стиле."""
EMBEDDING_FACTORIES: dict[str, ICreateEmbeddings] = {
    Providers.OPENAI.value: _create_openai_embeddings,
    Providers.LOCAL.value: _create_sentence_transformer_embeddings,
}

"""Сборщики моделей ИИ разных провайдеров."""

import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from langchain_gigachat import GigaChat
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.agent.src.config import CompletionConfig, EmbeddingConfig, Providers
from app.agent.src.storage.qdrant import QdrantStorage

if TYPE_CHECKING:
    from langchain.chat_models import BaseChatModel
    from langchain.embeddings import Embeddings
    from langchain_core.documents import Document
    from langchain_core.runnables import Runnable
    from pydantic import DirectoryPath, FilePath

LOGGER = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]
ALLOWED_EXTS = frozenset({".txt", ".docx", ".pdf", ".md", ".csv", ".xls", ".xlsx"})
MAX_DOCUMENT_SIZE = 25 * 1024 * 1024


class ScenarAIstModel:
    """Модель ИИ Сценариста с обработчиками эмбеддингов."""

    retrievers: list[Runnable[str, list[Document]]]
    chat: BaseChatModel
    max_chat_invokes: int
    system_prompt: str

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
        self.retrievers = []
        self._on_progress = on_progress

        if embed_cfg is not None and embed_cfg.collections:
            prvdr = embed_cfg.provider.value.strip().lower()
            embed = EMBEDDING_FACTORIES[prvdr](embed_cfg)
            dimension = len(embed.embed_query("ScenarAIst dimension check"))
            if dimension != embed_cfg.dim:
                raise ValueError(f"Размерность '{embed_cfg.dim}', ожидалось {dimension}.")

            embedding_id = "_".join((prvdr, embed_cfg.base_url, embed_cfg.model, str(embed_cfg.dim)))

            prepared = [(cfg, self.__list_files(cfg.path)) for cfg in embed_cfg.collections]
            total_files = sum(len(files) for _, files in prepared)
            total = max(total_files + len(prepared), 1)
            self.__notify_progress(0, total, f"Найдено документов: {total_files}")

            storage = QdrantStorage(
                db_path=embed_cfg.db_path,
                embeddings=embed,
                dim=embed_cfg.dim,
                embedding_id=embedding_id,
            )
            processed = 0
            for cfg, files in prepared:
                if not files:
                    LOGGER.warning("В каталоге '%s' нет поддерживаемых документов для индексации.", cfg.path)
                    continue

                collection_name = storage.set_collection(cfg=cfg, files=files) or "None"
                processed += 1
                self.__notify_progress(processed, len(prepared), collection_name)

            self.retrievers.extend(storage.as_retriever())
            if len(self.retrievers) <= 0:
                self.__notify_progress(0, 0, "Коллекции для индексации не настроены.")
            else:
                self.__notify_progress(total, total, "Индексация завершена.")

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    def __notify_progress(self, current: int, total: int, message: str) -> None:
        if self._on_progress is not None:
            self._on_progress(current, total, message)

    @staticmethod
    def __list_files(path: DirectoryPath) -> list[FilePath]:
        """Вернуть все поддерживаемые файлы каталога в стабильном порядке."""
        files: list[FilePath] = []
        for file_path in path.rglob("*"):
            if not file_path.is_file():
                continue
            if file_path.suffix.casefold() not in ALLOWED_EXTS:
                LOGGER.warning("Файл '%s' пропущен: не то расширение.", file_path)
                continue
            size = file_path.stat().st_size
            if size > MAX_DOCUMENT_SIZE:
                mes = "Файл '%s' пропущен: размер %d байт превышает лимит %d байт."
                LOGGER.warning(mes, file_path, size, MAX_DOCUMENT_SIZE)
                continue
            files.append(file_path)
        return sorted(files)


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

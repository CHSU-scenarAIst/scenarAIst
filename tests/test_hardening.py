"""Regression tests for the security and reliability fixes in TODO.md."""

from typing import TYPE_CHECKING, cast

import pytest

from langchain_core.documents import Document
from langgraph.graph import END

from src.agent.agent import ScenarAIstAgent, _is_retryable_api_error
from src.agent.model import CompletionConfig, EmbeddingConfig, Providers
from src.agent.schema import AgentState
from src.agent.vec_db import VectoreStoreBuilder

if TYPE_CHECKING:
    from langchain_core.retrievers import BaseRetriever


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def test_sqlite_identifier_is_quoted() -> None:
    """An identifier containing SQL syntax remains a single quoted identifier."""
    malicious = 'old"; DROP TABLE collection_meta; --'
    check(
        VectoreStoreBuilder._quote_identifier(malicious)
        == '"old""; DROP TABLE collection_meta; --"',
        "SQL metacharacters were not quoted as part of the identifier.",
    )


def test_only_safe_legacy_table_names_are_reused() -> None:
    check(
        VectoreStoreBuilder._is_safe_table_name("collection_123456789abc_abcdef12"),
        "Generated table name should satisfy the safe identifier pattern.",
    )
    check(
        not VectoreStoreBuilder._is_safe_table_name('bad"; DROP TABLE x;--_abcdef12'),
        "A legacy SQL payload must not be accepted as a reusable table name.",
    )


def test_sqlite_identifier_rejects_nul_byte() -> None:
    with pytest.raises(ValueError):
        VectoreStoreBuilder._quote_identifier("table\x00name")


def test_tls_verification_is_enabled_by_default() -> None:
    check(
        CompletionConfig(provider=Providers.OPENAI).verify_ssl_certs,
        "TLS verification is disabled for chat completion by default.",
    )
    check(
        EmbeddingConfig(provider=Providers.OPENAI).verify_ssl_certs,
        "TLS verification is disabled for embeddings by default.",
    )


def test_llm_invocation_budget_is_bounded() -> None:
    with pytest.raises(ValueError):
        CompletionConfig(provider=Providers.OPENAI, max_invokes=101)


class ProviderApiError(Exception):
    def __init__(self, status_code: int) -> None:
        super().__init__(f"Provider API returned {status_code}.")
        self.status_code = status_code


def test_retry_classifier_accepts_transient_status_codes() -> None:
    check(_is_retryable_api_error(ProviderApiError(503)), "HTTP 503 should be retried.")
    check(_is_retryable_api_error(ProviderApiError(429)), "HTTP 429 should be retried.")


def test_retry_classifier_rejects_non_transient_errors() -> None:
    check(
        not _is_retryable_api_error(ValueError("invalid configuration")),
        "A non-transient configuration error must not be retried.",
    )


def test_router_stops_when_call_budget_is_exhausted() -> None:
    agent = object.__new__(ScenarAIstAgent)
    agent._tools = []
    agent._min_steps = 10

    state = AgentState(invokes_count=2, invokes_max=2)
    check(
        agent._router_node(state) == END,
        "The router must stop when the LLM invocation budget is exhausted.",
    )


def test_retrieve_node_does_not_consume_llm_call_budget() -> None:
    class EmptyRetriever:
        def invoke(self, _query: str) -> list[Document]:
            return []

    agent = object.__new__(ScenarAIstAgent)
    agent._retrievers = [cast("BaseRetriever", EmptyRetriever())]
    update = agent._retrieve_node(AgentState())

    check(
        "invokes_count" not in update,
        "Retrieval must not consume the LLM invocation budget.",
    )

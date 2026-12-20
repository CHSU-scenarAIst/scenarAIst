"""Regression tests for security and reliability guarantees."""

import pytest
from langgraph.graph import END

from app.agent.src.__main__ import create_app
from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.config import (
    AppConfig,
    BackendConfig,
    CompletionConfig,
    EmbeddingConfig,
    Providers,
)
from app.agent.src.schema import AgentResponse, AgentState
from app.agent.tests.assertions import check


def test_tls_verification_is_enabled_by_default() -> None:
    # Arrange
    completion_config = CompletionConfig(provider=Providers.OPENAI)
    embedding_config = EmbeddingConfig(provider=Providers.OPENAI)

    # Act
    completion_tls = completion_config.verify_ssl_certs
    embedding_tls = embedding_config.verify_ssl_certs

    # Assert
    check(completion_tls, "TLS verification is disabled for chat completion by default.")
    check(embedding_tls, "TLS verification is disabled for embeddings by default.")


def test_llm_invocation_budget_is_bounded() -> None:
    # Arrange
    provider = Providers.OPENAI
    excessive_budget = 101

    # Act
    with pytest.raises(ValueError):
        CompletionConfig(provider=provider, max_chat_invokes=excessive_budget)

    # Assert
    # pytest.raises checks the expected exception type.


def test_router_stops_when_call_budget_is_exhausted() -> None:
    # Arrange
    agent = object.__new__(ScenarAIstAgent)
    agent._tools = []
    agent._min_steps = 10
    state = AgentState(response=AgentResponse(query=""), invokes_count=2, invokes_max=2)

    # Act
    destination = agent._router_node(state)

    # Assert
    check(destination == END, "The router must stop when the LLM invocation budget is exhausted.")


def test_fastapi_dependencies_are_not_http_parameters() -> None:
    # Arrange
    app = create_app(
        AppConfig(
            backend=BackendConfig(),
            completion=CompletionConfig(provider=Providers.OPENAI),
            embeddings=None,
            actions={},
        )
    )

    # Act
    schema = app.openapi()

    # Assert
    operations = (
        ("/api/backend/health", "get"),
        ("/api/backend/retry", "post"),
        ("/api/backend/events", "get"),
        ("/api/scenarios/generate", "post"),
    )
    for path, method in operations:
        parameters = schema["paths"][path][method].get("parameters", [])
        check(
            not parameters,
            f"FastAPI dependencies were exposed as HTTP parameters for {method.upper()} {path}.",
        )

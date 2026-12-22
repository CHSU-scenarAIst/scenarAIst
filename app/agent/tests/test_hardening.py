"""Regression tests for security and reliability guarantees."""

import pytest
from pytest_check import check

from app.agent.src.__main__ import create_app
from app.agent.src.config import (
    AppConfig,
    BackendConfig,
    CompletionConfig,
    EmbeddingConfig,
    Providers,
)
from app.agent.src.tools import AgentToolsBuilder


def test_tls_verification_is_enabled_by_default() -> None:
    # Arrange
    completion_config = CompletionConfig(provider=Providers.OPENAI)
    embedding_config = EmbeddingConfig(provider=Providers.OPENAI)

    # Act
    completion_tls = completion_config.verify_ssl_certs
    embedding_tls = embedding_config.verify_ssl_certs

    # Assert
    check.is_true(completion_tls, "TLS verification is disabled for chat completion by default.")
    check.is_true(embedding_tls, "TLS verification is disabled for embeddings by default.")


def test_llm_invocation_budget_is_bounded() -> None:
    # Arrange
    provider = Providers.OPENAI
    excessive_budget = 101

    # Act
    with pytest.raises(ValueError):
        CompletionConfig(provider=provider, max_chat_invokes=excessive_budget)

    # Assert
    # pytest.raises checks the expected exception type.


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
        ("/api/health", "get"),
        ("/api/retry", "post"),
        ("/api/events", "get"),
        ("/api/scenarios/generate", "post"),
    )
    for path, method in operations:
        parameters = schema["paths"][path][method].get("parameters", [])
        check.is_true(
            not parameters,
            f"FastAPI dependencies were exposed as HTTP parameters for {method.upper()} {path}.",
        )



def test_agent_tool_schemas_resolve_runtime_managed_state_annotations() -> None:
    # Arrange
    tools = AgentToolsBuilder(actions={"WAIT": "Ожидание"}).tools

    # Act
    schemas = [agent_tool.tool_call_schema.model_json_schema() for agent_tool in tools]

    # Assert
    check.is_true(len(schemas) == len(tools), "Не удалось построить схемы аргументов инструментов.")
    check.is_true(all(schemas), "Схемы аргументов инструментов не должны быть пустыми.")

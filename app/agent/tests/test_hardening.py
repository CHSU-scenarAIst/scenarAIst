"""Regression tests for security and reliability guarantees."""

from pathlib import Path  # noqa: TC003
from types import SimpleNamespace
from typing import cast

import pytest
from fastapi import HTTPException, Request
from pydantic import SecretStr
from pytest_check import check

from app.agent.src.__main__ import create_app
from app.agent.src.config import (
    AppConfig,
    BackendConfig,
    CompletionConfig,
    EmbeddingConfig,
    Providers,
)
from app.agent.src.deps import require_api_key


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


def test_embeddings_section_is_optional(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    (tmp_path / "config.yaml").write_text("completion:\n  provider: openai\n", encoding="utf-8")
    (tmp_path / "actions.yaml").write_text('USE: "Использовать"\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    # Act
    config = AppConfig.from_file()

    # Assert
    check.is_none(config.embeddings, "The embeddings section must be optional.")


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


def test_api_key_dependency_allows_request_when_admin_key_is_not_configured() -> None:
    # Arrange
    dependency = require_api_key.dependency
    if dependency is None:
        pytest.fail("API key dependency is not configured.")

    request = cast(
        "Request",
        SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace())),
    )

    # Act
    dependency(request, None)

    # Assert
    # An unconfigured optional key must not cause an application error.


def test_api_key_dependency_rejects_invalid_key_when_configured() -> None:
    # Arrange
    dependency = require_api_key.dependency
    if dependency is None:
        pytest.fail("API key dependency is not configured.")

    state = SimpleNamespace(admin_api_key=SecretStr("expected-secret"))
    request = cast("Request", SimpleNamespace(app=SimpleNamespace(state=state)))

    # Act / Assert
    with pytest.raises(HTTPException) as error:
        dependency(request, "incorrect-secret")

    check.equal(error.value.status_code, 401)

"""Зависимости FastAPI для доступа к агенту и конфигурции."""

import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import APIKeyHeader

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.runner import AgentRunner

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@Depends
def require_api_key(
    request: Request,
    x_api_key: Annotated[str | None, Security(api_key_header)] = None,
) -> None:
    admin_api_key = getattr(request.app.state, "admin_api_key", None)
    if admin_api_key is None:
        return

    expected: str = admin_api_key.get_secret_value()
    if not expected:
        return

    if not x_api_key or not secrets.compare_digest(
        x_api_key.encode("utf-8"),
        expected.encode("utf-8"),
    ):
        raise HTTPException(status_code=401, detail="Неверный или отсутствующий X-API-Key")


def _get_runner(request: Request) -> AgentRunner:
    return request.app.state.runner  # type: ignore[no-any-return]


def _get_agent(request: Request) -> ScenarAIstAgent:
    agent = request.app.state.agent
    if agent is None:
        raise HTTPException(status_code=503, detail="Агент не инициализирован.")
    return agent  # type: ignore[no-any-return]


# def _get_config(request: Request) -> AppConfig:
#     return request.app.state.config  # type: ignore[no-any-return]


RunnerDep = Annotated[AgentRunner, Depends(_get_runner)]
AgentDep = Annotated[ScenarAIstAgent, Depends(_get_agent)]
# ConfigDep = Annotated[AppConfig, Depends(_get_config)]

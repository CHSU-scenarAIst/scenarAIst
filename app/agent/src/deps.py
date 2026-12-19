"""Зависимости FastAPI для доступа к агенту и конфигурции."""

from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, HTTPException, Request

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.config import AppConfig

if TYPE_CHECKING:
    from app.agent.src.runner import AgentRunner


def get_agent(request: Request) -> ScenarAIstAgent:
    """Получить собранный агент из app.state."""
    agent = request.app.state.agent
    if agent is None:
        raise HTTPException(status_code=503, detail="Агент не инициализирован")
    return agent  # type: ignore[no-any-return]


def get_config(request: Request) -> AppConfig:
    """Получить конфигурацию приложения."""
    return request.app.state.config  # type: ignore[no-any-return]


AgentDep = Annotated[ScenarAIstAgent, Depends(get_agent)]
ConfigDep = Annotated[AppConfig, Depends(get_config)]

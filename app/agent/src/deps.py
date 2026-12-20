"""Зависимости FastAPI для доступа к агенту и конфигурции."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.config import AppConfig
from app.agent.src.runner import AgentRunner


def _get_runner(request: Request) -> AgentRunner:
    return request.app.state.runner  # type: ignore[no-any-return]


def _get_agent(request: Request) -> ScenarAIstAgent:
    """Получить собранный агент из app.state."""
    agent = request.app.state.agent
    if agent is None:
        raise HTTPException(status_code=503, detail="Агент не инициализирован")
    return agent  # type: ignore[no-any-return]


def _get_config(request: Request) -> AppConfig:
    """Получить конфигурацию приложения."""
    return request.app.state.config  # type: ignore[no-any-return]


RunnerDep = Annotated[AgentRunner, Depends(_get_runner)]
AgentDep = Annotated[ScenarAIstAgent, Depends(_get_agent)]
ConfigDep = Annotated[AppConfig, Depends(_get_config)]

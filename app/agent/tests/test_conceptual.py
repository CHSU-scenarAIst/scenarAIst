"""Концептуальные проверки сборки агента и сериализации результата."""

from pathlib import Path

import pytest

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.model import AgentModel
from app.agent.src.schema import AgentResponse, Scenario, Step
from app.agent.tests.assertions import check


@pytest.mark.integration
@pytest.mark.skipif(
    not Path("config.yaml").is_file(),
    reason="Requires a local config.yaml, which is intentionally not tracked.",
)
def test_agent_builds_graph_from_current_config() -> None:
    """Агент собирает граф с обязательными служебными узлами."""
    # Arrange
    agent = ScenarAIstAgent(AgentModel())

    # Act
    agent.build()
    nodes = set(agent.agent.get_graph().nodes)

    # Assert
    required_nodes = {"chat_node", "__start__", "__end__"}
    check(required_nodes <= nodes, f"В графе агента отсутствуют узлы: {required_nodes - nodes}.")


def test_agent_response_preserves_text_and_tree_structure() -> None:
    """Представление ответа сохраняет текст и древовидную структуру сценария."""
    # Arrange
    response = AgentResponse(
        answer="Текстовое сообщение агента.",
        scenario=Scenario(steps=[Step[str](actor="Персонал", target="Объект", action="USE")]),
    )

    # Act
    data = response.model_dump()

    # Assert
    check(isinstance(data["answer"], str), "Ответ агента должен сериализоваться в строку.")
    check(isinstance(data["scenario"]["steps"], list), "Шаги сценария должны сериализоваться в список.")
    check(
        len(data["scenario"]["steps"]) == 1 and isinstance(data["scenario"]["steps"][0], dict),
        "Шаг сценария должен сериализоваться в словарь.",
    )

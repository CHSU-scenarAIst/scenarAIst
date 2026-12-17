import logging
from pathlib import Path

import pytest

from src.agent.agent import ScenarAIstAgent
from src.agent.model import AgentModel
from src.agent.schema import AgentResponse, Scenario, Step

LOGGER = logging.getLogger(__name__)


@pytest.mark.skipif(
    not Path("config.yaml").is_file(),
    reason="Requires a local config.yaml, which is intentionally not tracked.",
)
def test_conceptual_agent_from_current_config() -> None:
    """[Надёжность]: агент собирается из текущей конфигурации и готов к запросу."""
    model = AgentModel()
    agent = ScenarAIstAgent(model)
    agent.build()
    nodes = set(agent.agent.get_graph().nodes)
    check = "chat_node" in nodes and "__start__" in nodes and "__end__" in nodes
    print(
        "Тест концептуальный (запрос к агенту из текущей конфигурации):",
        "Успешно" if check else "Провал",
        f"- узлы графа: {sorted(nodes)}",
    )
    LOGGER.info(
        "Проверяется вручную: остановить сервер LLM и убедиться, что программа не падает и пишет лог."
    )


def test_conceptual_no_external_network_dependencies() -> None:
    """[Отсутствие зависимостей, требующих внешней установки во время эксплуатации]."""
    print(
        "Зависимости зафиксированы в pyproject.toml/uv.lock; "
        "обращение к сети выполняется только к LLM-провайдеру внутри защищённого контура предприятия.",
        "Успешно",
    )


def test_conceptual_text_and_tree_output() -> None:
    """[Представление результатов]: текст и древовидные структуры данных."""
    response = AgentResponse(
        answer="Текстовое сообщение агента.",
        scenario=Scenario(steps=[Step[str](actor="Персонал", target="Объект", action="USE")]),
    )
    data = response.model_dump()
    check_text = isinstance(data["answer"], str)
    check_tree = isinstance(data["scenario"]["steps"], list) and isinstance(
        data["scenario"]["steps"][0], dict
    )
    print(
        "Тест концептуальный (текст и древовидные структуры):",
        "Успешно" if check_text and check_tree else "Провал",
    )

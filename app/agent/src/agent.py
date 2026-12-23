"""Сборка модели ИИ Сценариста с инструментами и определённым форматом вывода."""

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from langchain.messages import HumanMessage, SystemMessage
from langchain_classic.retrievers import EnsembleRetriever
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.src.state import AgentState
from app.agent.src.tools import AgentToolsBuilder

if TYPE_CHECKING:
    from app.agent.src.model import ScenarAIstModel


LOGGER = logging.getLogger(__name__)


class ScenarAIstAgent:
    """АгентСценарист. Модель ИИ Сценариста с инструментами создания Сценария."""

    def __init__(self, model: ScenarAIstModel, actions: dict[str, str]) -> None:
        # * Модель ИИ Сценариста.
        self._model = model
        # * Инструменты модели ИИ.
        self._tools = AgentToolsBuilder(actions=actions).tools
        # * Агент-Сценарист.
        self._llm = self._model.chat.bind_tools(self._tools)

    def build(self) -> None:
        """Сборка ИИ-агента."""

        builder = StateGraph(AgentState)
        builder.add_node(CHAT_NODE, self._chat_node)
        builder.add_node(RETRIVE_NODE, self._retrieve_node)
        builder.add_edge(START, RETRIVE_NODE)
        builder.add_edge(RETRIVE_NODE, CHAT_NODE)

        conditional_edges = [END, CHAT_NODE]
        if self._tools:
            tool_node = ToolNode(self._tools)
            builder.add_node(TOOL_NODE, tool_node)
            builder.add_edge(TOOL_NODE, CHAT_NODE)
            conditional_edges.append(TOOL_NODE)

        builder.add_conditional_edges(CHAT_NODE, self._router_node, conditional_edges)

        self.agent = builder.compile()
        LOGGER.debug("StateGraph (mermaid)\n%s", self.agent.get_graph().draw_mermaid())

    def invoke(self, task: str, min_steps: int, instruct: str) -> str:
        """API для отправки запросов ИИ-агенту."""

        if not (task := task.strip()):
            raise ValueError("Задача не может быть пустой.")

        msg = "[invoke] -- Task: '%.90s...', min_step: '%s', instruct: '%s'"
        LOGGER.info(msg, task, min_steps, instruct)
        try:
            state = AgentState.from_back_request(task=task, instruct=instruct, min_steps=min_steps)
            if (count := state.count_steps()) <= 0:
                return state.serialize()
            LOGGER.info("Recived Scenario from 'back_request': %d Steps.", count)
        except Exception:
            LOGGER.info("Task is not 'back_request'.")
            task += f"<instruct>{instruct}</instruct>" if instruct else ""
            state = AgentState.from_task(task=task, min_steps=min_steps)

        state.messages = [
            SystemMessage(
                SYSTEM_PROMPT
                + self._model.system_prompt
                + f"<time_now>{datetime.now(UTC):%B %d, %Y}.</time_now>"
            ),
            HumanMessage(task),
        ]
        state.remaining_steps = self._model.max_chat_invokes
        LOGGER.debug(LOG_PATTERN, "Start AgentState", state)
        try:
            data = self.agent.invoke(input=state)
        except Exception as e:
            msg = "Не удалось получить ответ от модели ИИ."
            LOGGER.exception(msg, exc_info=e)
            state.answer = msg + str(e)
            return state.serialize()

        result = AgentState.model_validate(data).model_copy(deep=True).serialize()
        LOGGER.info(LOG_PATTERN, "invoke", result)
        return result

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации

    def _retrieve_node(self, state: AgentState) -> dict[str, Any]:
        if not self._model.retrievers:
            return {
                "messages": [HumanMessage(NO_RETRIEVERS)],
            }

        retriever = EnsembleRetriever(
            retrievers=self._model.retrievers,
            weights=[1.0] * len(self._model.retrievers),
            id_key="chunk_id",
        )
        documents = retriever.invoke(state.task)[:5]
        sources = {
            index: {
                "source": f"{doc.metadata.get('source_file', doc.metadata.get('source', '-'))}",
                "content": f"{doc.page_content}",
            }
            for index, doc in enumerate(documents, start=1)
        }

        if not sources:
            return {
                "messages": [HumanMessage(NO_DOCUMENTS)],
            }

        return {
            "messages": [HumanMessage(f"<sources>\n{self._format_sources(sources)}\n</sources>")],
            "sources": sources,
        }

    @staticmethod
    def _format_sources(sources: dict[int, dict[str, str]]) -> str:
        return "\n".join(
            f'<source id="{index}" file="{item["source"]}">\n{item["content"]}\n</source>'
            for index, item in sources.items()
        )

    def _chat_node(self, state: AgentState) -> dict[str, Any]:
        prompt = [*state.messages]
        if state.min_steps > state.count_steps():
            msg = "<system>Scenario is not complete! Use tool 'insert_step' to add some Steps.</system>"
            sys_msg = HumanMessage(msg)
            prompt.append(sys_msg)
        result = self._llm.invoke(prompt)
        last_message = str(result.content)
        LOGGER.info(LOG_PATTERN, CHAT_NODE, last_message.strip()[:100])
        return {
            "messages": [result],
            "answer": last_message,
            "invokes_count": 1,
        }

    def _router_node(self, state: AgentState) -> str:
        if state.remaining_steps <= 2:  # noqa: PLR2004
            LOGGER.warning(LOG_ROUTING, f"Осталось шагов: {state.remaining_steps}", END)
            return END

        if self._tools and tools_condition(state) == "tools":
            LOGGER.info(LOG_ROUTING, f"{state.invokes_count}/{state.remaining_steps}", TOOL_NODE)
            return TOOL_NODE

        if state.count_steps() < state.min_steps:
            LOGGER.info(LOG_ROUTING, state.invokes_count, CHAT_NODE)
            return CHAT_NODE

        LOGGER.info(LOG_ROUTING, f"{state.invokes_count}/{state.remaining_steps}", END)
        return END


LOG_PATTERN = "[%s] -- %s"
LOG_ROUTING = "[%s] --> [%s]"
RETRIVE_NODE = "retrieve_node"
CHAT_NODE = "chat_node"
TOOL_NODE = "tool_node"

# TODO переместить в config

SYSTEM_PROMPT = (
    "<system>"
    "- The purpose of your existence is to process behavioral instructions for personnel"
    " in a production environment, which will be used in VR training simulations."
    " These personnel instructions are referred to as 'Scenarios.'"
    "- A **Scenario** in a VR simulator is a structured sequence of discrete actions"
    " performed by personnel; it encompasses information regarding the situation, the environment,"
    " the individuals involved, the actions to be taken, and the available choices."
    "- If there is no data available for generation, you are required to state this."
    "- Never invent the contents, topics, or coverage of the connected knowledge base."
    "- When retrieval returns no documents, explicitly say that no relevant documents were found."
    "- Clearly distinguish general knowledge from facts retrieved from the knowledge base."
    "- You still have the opportunity to talk about various topics."
    "</system>"
    "<tools>Tool Usage Policy"
    "- **Scenario Creation:** Whenever the user asks to create, generate, or build a scenario,"
    " you **MUST** use the available tools."
    "- **No Direct Generation:** Never write an answer directly in your text response"
    " without executing the corresponding tool call first."
    "- When working with tools, always consider their output to be true and final."
    "- Before modifying a Scenario, always retrieve its current state."
    "</tools>"
)

NO_RETRIEVERS = (
    "<retrieval_status>NOT_CONFIGURED</retrieval_status>"
    " Поиск по базе знаний не настроен. Не делай выводов о её содержимом."
)

NO_DOCUMENTS = (
    "<retrieval_status>NO_RELEVANT_DOCUMENTS</retrieval_status>"
    " Поиск по подключённым базам знаний не вернул документов."
    " Не утверждай, что знаешь содержимое или охват базы."
    " Если вопрос касается её содержимого или конкретного устройства,"
    " прямо сообщи, что релевантные документы не найдены."
    " Общие сведения можно приводить только с явной пометкой,"
    " что они не получены из базы знаний."
)

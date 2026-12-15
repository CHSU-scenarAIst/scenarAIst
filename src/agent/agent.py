"""Сборка LLM-агента с инструментами и структурированным выводом.
- Получение Json-Сценария на вход (back_request).
- Ручная сборка ответа в Json.
"""

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Self

from langchain.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from tenacity import before_sleep_log, retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from src.agent.model import AgentModelBuilder
from src.agent.tools import AgentState, AgentToolsBuilder

if TYPE_CHECKING:
    from collections.abc import Callable

    from langchain_core.documents import Document
    from langchain_core.retrievers import BaseRetriever

LOGGER = logging.getLogger(__name__)


def _is_retryable_api_error(error: BaseException) -> bool:
    """Return whether an exception is likely to be a transient provider/API failure."""
    status_code = getattr(error, "status_code", None)
    if status_code is None:
        response = getattr(error, "response", None)
        status_code = getattr(response, "status_code", None)

    if status_code is not None:
        return status_code in {408, 425, 429, 500, 502, 503, 504}

    error_name = type(error).__name__.casefold()
    return any(
        token in error_name for token in ("timeout", "connection", "connect", "temporarilyunavailable")
    )


class ScenarAIstAgent:
    """АгентСценарист. Модель ИИ-Сценариста."""

    def __init__(
        self,
        progress_callback: Callable[[int, int, str], None] | None = None,
    ) -> None:
        model = AgentModelBuilder(progress_callback=progress_callback).build()
        # * Инструменты агента.
        self._tools = AgentToolsBuilder().build(data=model.actions_data)
        # * Агент-Сценарист.
        self._agent_llm = model.chat.bind_tools(self._tools)
        # * Главные инструкции агента
        self._system_prompt = SYSTEM_PROMPT + "<user>" + model.chat_cfg.system_prompt + "</user>"
        # * Обработчики эмбеддингов документов.
        self._retrievers = model.retrievers
        # * Векторное хранилище эмбеддингов
        self._vector_store = model.vector_store
        # * Максимальное число вызовов в одном ответе агента.
        self._max_invokes = model.chat_cfg.max_invokes
        LOGGER.info(model.chat_cfg.model_dump_json())
        if e_cfg := model.embed_cfg:
            LOGGER.info(e_cfg.model_dump_json())

    def build(self) -> Self:
        """Сборка ИИ-агента."""

        builder = StateGraph(AgentState)
        builder.add_node(CHAT_NODE, self._chat_node)

        if self._retrievers:
            builder.add_node(RETRIVE_NODE, self._retrieve_node)
            builder.add_edge(START, RETRIVE_NODE)
            builder.add_edge(RETRIVE_NODE, CHAT_NODE)
        else:
            builder.add_edge(START, CHAT_NODE)

        conditional_edges = [END, CHAT_NODE]
        if self._tools:
            tool_node = ToolNode(self._tools)
            builder.add_node(TOOL_NODE, tool_node)
            builder.add_edge(TOOL_NODE, CHAT_NODE)
            conditional_edges.append(TOOL_NODE)

        builder.add_conditional_edges(CHAT_NODE, self._router_node, conditional_edges)

        self.agent = builder.compile()
        LOGGER.debug("StateGraph (mermaid)\n%s", self.agent.get_graph().draw_mermaid())
        return self

    def invoke(self, task: str, min_steps: int, instruct: str) -> str:
        """API для отправки запросов ИИ-агенту."""

        LOGGER.info(
            "[invoke] -- Task: '%.90s...', min_step: '%s', instruct: '%s'",
            task,
            min_steps,
            instruct,
        )
        # * Минимальное число Шагов в Сценарии.
        self._min_steps = min_steps
        try:
            state = AgentState.from_back_request(task, instruct)
            if (count := state.response.count_steps()) <= 0:
                return state.response.serialize()
            LOGGER.info("Recived Scenario from 'back_request': %d Steps.", count)
        except Exception:
            LOGGER.info("Task is not 'back_request'.")
            task += f"<instruct>{instruct}</instruct>" if instruct else ""
            state = AgentState.from_task(task)

        state.messages = [SystemMessage(self._system_prompt), HumanMessage(task)]
        state.invokes_max = self._max_invokes
        LOGGER.debug(LOG_PATTERN, "Start AgentState", state)
        try:
            data = self.agent.invoke(input=state)
        except Exception:
            LOGGER.exception("Не удалось выполнить запрос к агенту.")
            state.response.answer = (
                "Не удалось получить ответ от языковой модели. "
                "Проверьте подключение и настройки провайдера и повторите запрос."
            )
            return state.response.serialize()

        response = AgentState.model_validate(data)
        scenario = response.response.model_copy(deep=True).serialize()
        LOGGER.info(LOG_PATTERN, "invoke", scenario)
        return scenario

    # ! [AI Note] Секция не_добавлять_в / удалить_из документации
    def _retrieve_node(self, state: AgentState) -> dict[str, Any]:
        response = state.response.model_copy(deep=True)
        docs: list[Document] = []
        for retriever in self._retrievers:
            try:
                docs.extend(self._invoke_retriever(retriever, response.query))
            except Exception:
                LOGGER.exception("Не удалось получить контекст из одного из RAG-источников.")
        LOGGER.info(
            "Контекст собран из %d документов:\n%s",
            len(docs),
            "\n".join(f"- {d} [{len(d.page_content)} симв.]" for d in docs),
        )
        sources = {
            i: {
                "source": f"<source>{d.metadata.get('source', '-')}</source>",
                "content": f"<content>{d.page_content}</content>",
            }
            for i, d in enumerate(docs, start=1)
        }
        response.sources = sources
        if self._retrievers and not docs:
            LOGGER.warning("По запросу не найдено документов в подключённых базах знаний.")
        LOGGER.info(LOG_PATTERN, RETRIVE_NODE, sources)
        return {
            "response": response,
        }

    def _chat_node(self, state: AgentState) -> dict[str, Any]:
        response = state.response.model_copy(deep=True)
        prompt = [*state.messages]
        if response.sources:
            prompt.append(HumanMessage(f"<retrieved_documents>{response.sources}</retrieved_documents>"))
        elif self._retrievers:
            prompt.append(
                HumanMessage(
                    "<retrieval_status>NO_RELEVANT_DOCUMENTS</retrieval_status>\n"
                    "Поиск по подключённым базам знаний не вернул документов. "
                    "Не утверждай, что знаешь содержимое или охват базы. "
                    "Если вопрос касается её содержимого или конкретного устройства, "
                    "прямо сообщи, что релевантные документы не найдены. "
                    "Общие сведения можно приводить только с явной пометкой, "
                    "что они не получены из базы знаний."
                )
            )
        else:
            prompt.append(
                HumanMessage(
                    "<retrieval_status>NOT_CONFIGURED</retrieval_status>\n"
                    "Поиск по базе знаний не настроен. Не делай выводов о её содержимом."
                )
            )
        if self._min_steps > response.count_steps():
            mes = "<system>Scenario is not complete! Use tool 'insert_step' to add some Steps.</system>"
            sys_mes = HumanMessage(mes)
            prompt.append(sys_mes)
        result = self._invoke_llm(prompt)
        last_message = str(result.content)
        response.answer = last_message
        LOGGER.info(LOG_PATTERN, CHAT_NODE, last_message.strip())
        return {
            "messages": [result],
            "response": response,
            "invokes_count": 1,
        }

    @retry(
        retry=retry_if_exception(_is_retryable_api_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=1, max=8),
        before_sleep=before_sleep_log(LOGGER, logging.WARNING),
        reraise=True,
    )
    def _invoke_llm(self, prompt: list[Any]) -> Any:
        """Invoke the LLM with bounded retries for transient API failures."""
        return self._agent_llm.invoke(prompt)

    @retry(
        retry=retry_if_exception(_is_retryable_api_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=1, max=8),
        before_sleep=before_sleep_log(LOGGER, logging.WARNING),
        reraise=True,
    )
    def _invoke_retriever(self, retriever: BaseRetriever, query: str) -> list[Document]:
        """Invoke a vector retriever with retries for transient embedding API failures."""
        return retriever.invoke(query)

    def close(self) -> None:
        """Release persistent resources owned by the agent."""
        if self._vector_store is not None:
            self._vector_store.close()

    def _router_node(self, state: AgentState) -> str:
        invokes_count = state.invokes_count
        invokes_max = state.invokes_max
        if self._tools and getattr(state.messages[-1], "tool_calls", []):
            if invokes_count < invokes_max:
                LOGGER.info(LOG_ROUTE, f"{invokes_count}/{invokes_max}", TOOL_NODE)
                return TOOL_NODE

            LOGGER.info(LOG_ROUTE, f"{invokes_count}/{invokes_max}", END)
            return END

        if invokes_count >= invokes_max:
            LOGGER.warning(
                LOG_ROUTE,
                f"{invokes_count}/{invokes_max}",
                END,
            )
            return END

        if self._min_steps > state.response.count_steps():
            LOGGER.info(LOG_ROUTE, invokes_count, CHAT_NODE)
            return CHAT_NODE

        LOGGER.info(LOG_ROUTE, f"{invokes_count}/{invokes_max}", END)
        return END


LOG_PATTERN = "[%s] -- %s"
LOG_ROUTE = "[%s] --> [%s]"
RETRIVE_NODE = "retrieve_node"
CHAT_NODE = "chat_node"
TOOL_NODE = "tool_node"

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
    f"<time_now>{datetime.now(UTC):%B %d, %Y}.</time_now>"
    "<tools>Tool Usage Policy"
    "- **Scenario Creation:** Whenever the user asks to create, generate, or build a scenario,"
    " you **MUST** use the available tools."
    "- **No Direct Generation:** Never write an answer directly in your text response"
    " without executing the corresponding tool call first."
    "- When working with tools, always consider their output to be true and final."
    "- Before modifying a Scenario, always retrieve its current state."
    "</tools>"
)

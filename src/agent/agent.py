"""Сборка LLM-агента с инструментами и структурированным выводом.
- Получение Json-Сценария на вход (back_request).
- Ручная сборка ответа в Json.
"""

import logging
from datetime import UTC, datetime
from typing import Any, Self

from langchain.messages import HumanMessage, SystemMessage
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from tenacity import before_sleep_log, retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from src.agent.model import AgentModelBuilder
from src.agent.tools import AgentState, AgentToolsBuilder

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
        token in error_name
        for token in ("timeout", "connection", "connect", "temporarilyunavailable")
    )


class ScenarAIstAgent:
    """АгентСценарист. Модель ИИ-Сценариста."""

    def __init__(self) -> None:
        model = AgentModelBuilder().build()
        self._tools = AgentToolsBuilder().build(data=model.actions_data)  # * Инструменты агента.
        self._agent_llm = model.chat.bind_tools(self._tools)  # * Агент-Сценарист.
        self._system_prompt = (
            _SYSTEM_PROMPTS[model.chat_cfg.language]
            + f"<time_now>{datetime.now(UTC):%B %d, %Y}.</time_now>"
            + "<user>"
            + model.chat_cfg.system_prompt
            + "</user>"
        )  # * Главные инструкции агента
        self._retrievers = model.retrievers  # * Обработчики эмбеддингов документов.
        self._vector_store = model.vector_store
        self._max_invokes = model.chat_cfg.max_invokes  # * Максимальное число вызовов в одном ответе агента.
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
        self._min_steps = max(0, min_steps)  # * Минимальное число Шагов в Сценарии.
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
        LOGGER.info(LOG_PATTERN, RETRIVE_NODE, sources)
        return {
            "response": response,
        }

    def _chat_node(self, state: AgentState) -> dict[str, Any]:
        response = state.response.model_copy(deep=True)
        prompt = [*state.messages, HumanMessage(str(response.sources))]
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

_SYSTEM_PROMPTS = {
    "ru": (
        "<system>"
        "Ты — ИИ-сценарист. Твоя задача — обрабатывать поведенческие инструкции для персонала "
        "производственной среды, используемые в VR-тренажёрах. Такие инструкции называются сценариями. "
        "Сценарий — структурированная последовательность атомарных действий персонала с указанием "
        "ситуации, среды, участников, объектов, выполняемых действий и доступных вариантов. "
        "Если данных для генерации недостаточно, прямо сообщи об этом. Ты также можешь обсуждать "
        "другие темы, когда пользователь этого просит."
        "</system>"
        "<tools>Правила использования инструментов"
        "- При создании или генерации сценария обязательно используй доступные инструменты."
        "- Не создавай и не изменяй шаги сценария напрямую в текстовом ответе."
        "- Считай результаты инструментов актуальным состоянием сценария."
        "- Перед изменением сценария сначала получи его текущее состояние."
        "</tools>"
    ),
    "en": (
        "<system>"
        "Your purpose is to process behavioral instructions for personnel in a production environment "
        "used in VR training simulations. These instructions are called Scenarios. A Scenario is a "
        "structured sequence of atomic personnel actions and includes the situation, environment, "
        "participants, objects, actions, and available choices. State clearly when generation data "
        "is insufficient. You may also discuss other topics when asked."
        "</system>"
        "<tools>Tool Usage Policy"
        "- Whenever the user asks to create or generate a scenario, you MUST use the available tools."
        "- Do not create or modify scenario steps directly in your text response."
        "- Treat tool results as the current scenario state."
        "- Retrieve the current scenario before modifying it."
        "</tools>"
    ),
}

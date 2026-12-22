"""Регрессионные тесты передачи состояния между узлами LangGraph."""

from types import SimpleNamespace
from typing import Any

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_core.retrievers import BaseRetriever
from langchain_core.runnables import RunnableLambda
from pytest_check import check

from app.agent.src.agent import ScenarAIstAgent
from app.agent.src.schema import AgentResponse, AgentState


class StaticRetriever(BaseRetriever):
    """Возвращает фиксированный набор документов для тестирования графа."""

    documents: list[Document]

    def _get_relevant_documents(
        self,
        query: str,
        *,
        run_manager: CallbackManagerForRetrieverRun,
    ) -> list[Document]:
        return self.documents


def test_graph_returns_answer_and_retrieved_sources() -> None:
    # Arrange
    source_document = Document(
        page_content="Содержимое документа.",
        metadata={"chunk_id": "chunk-1", "source_file": "manual.md"},
    )
    retriever = StaticRetriever(documents=[source_document])

    agent = ScenarAIstAgent.__new__(ScenarAIstAgent)
    setattr(
        agent,
        "_model",
        SimpleNamespace(vector_store=SimpleNamespace(retrievers=[retriever])),
    )
    setattr(agent, "_tools", [])
    def generate_answer(_messages: list[AnyMessage]) -> AIMessage:
        return AIMessage(content="Ответ модели.")

    setattr(agent, "_llm", RunnableLambda(generate_answer))
    agent.build()

    state = AgentState.from_task(task="Вопрос по документу", min_steps=0)
    state.messages = [HumanMessage(content=state.task)]
    state.remaining_steps = 10

    # Act
    graph = getattr(agent, "agent")
    data: Any = graph.invoke(input=state)
    response = AgentResponse.model_validate_json(
        AgentState.model_validate(data).model_copy(deep=True).serialize()
    )

    # Assert
    check.equal(response.answer, "Ответ модели.")
    check.equal(
        response.sources,
        {
            1: {
                "source": "<source>manual.md</source>",
                "content": "<content>Содержимое документа.</content>",
            }
        },
    )

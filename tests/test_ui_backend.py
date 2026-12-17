"""Tests for the Python-to-QML backend bridge."""

from src.ui import QtBackend


class FakeHandler:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def create_one(self, task: str, min_steps: str, instruct: str) -> str:
        self.calls.append((task, min_steps, instruct))
        return "generated response"

    def read_lines_from_file(self, path: str) -> list[str]:
        return []

    def save(self, path: str, name: str, response: str) -> None:
        return None

    def read_as_csv(self, text: str) -> list[str | int]:
        return [text, 0, ""]

    def read_as_back_request(self, path: str) -> str:
        return ""


def test_backend_does_not_emit_completion_without_handler() -> None:
    backend = QtBackend(None, write_response=False)
    responses: list[tuple[str, str, bool]] = []
    backend.responseReady.connect(lambda uid, response, write: responses.append((uid, response, write)))

    backend.createOne("request-id", "task", "3", "")

    assert responses == []


def test_backend_uses_connected_handler_for_generation() -> None:
    backend = QtBackend(None, write_response=False)
    handler = FakeHandler()
    responses: list[tuple[str, str, bool]] = []
    backend.responseReady.connect(lambda uid, response, write: responses.append((uid, response, write)))
    backend.set_handler(handler)

    backend.createOne("request-id", "task", "3", "instruction")

    assert handler.calls == [("task", "3", "instruction")]
    assert responses == [("request-id", "generated response", False)]

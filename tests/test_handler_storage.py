from pathlib import Path

from src.ui.handler import HandlerBackend


class StubInvoker:
    def invoke(self, task: str, min_steps: int, add_instruct: str) -> str:
        return ""


def test_save_replaces_file_atomically_and_keeps_backup(tmp_path: Path) -> None:
    target = tmp_path / "scenario.json"
    backend = HandlerBackend(invoker=StubInvoker(), write_response=False)

    backend.save("", str(target), '{"answer": "first"}')
    assert target.read_text(encoding="utf-8") == '{"answer": "first"}'
    assert not target.with_suffix(".json.bak").exists()

    backend.save("", str(target), '{"answer": "second"}')

    assert target.read_text(encoding="utf-8") == '{"answer": "second"}'
    assert target.with_suffix(".json.bak").read_text(encoding="utf-8") == '{"answer": "first"}'
    assert not list(tmp_path.glob("." + target.name + ".*.tmp"))

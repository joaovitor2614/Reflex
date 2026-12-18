from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from app.repositories.datasets import DatasetRepository
from app.well_tie import quality
from app.well_tie.config import QualityConfig, TieInputs
from scripts.make_synthetic import generate


@pytest.fixture(scope="session")
def data_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("data")
    generate(root)
    return root


@pytest.fixture
def repository(data_dir: Path) -> DatasetRepository:
    return DatasetRepository(data_dir)


@pytest.fixture
def inputs(repository: DatasetRepository) -> TieInputs:
    return repository.tie_inputs("WELL-02", "DT", "RHOB", "field", "ricker25_rot30", "synthetic")


class FakeChat:
    """Replays a script of (tool name, arguments); finishes when the script ends."""

    def __init__(self, script: Sequence[tuple[str, dict[str, Any]] | None]) -> None:
        self.script = list(script)
        self.seen: list[Sequence[Any]] = []

    def bind_tools(self, tools: Sequence[Any]) -> FakeChat:
        return self

    def invoke(self, messages: Sequence[Any]) -> AIMessage:
        self.seen.append(messages)
        step = self.script.pop(0) if self.script else ("finish", {"summary": "done"})
        if step is None:
            return AIMessage(content="I would rather talk.")
        name, args = step
        call = {"name": name, "args": {"reason": "test", **args}, "id": f"call-{len(messages)}"}
        return AIMessage(content="", tool_calls=[call])


def range_script(inputs: TieInputs) -> list[tuple[str, dict[str, Any]]]:
    """The two calls that open every run: look at the candidates, take the longest."""
    best = quality.candidate_ranges(inputs, QualityConfig())[0]
    return [
        ("suggest_tie_range", {}),
        ("set_tie_range", {"top_ms": best.top_ms, "bottom_ms": best.bottom_ms}),
    ]

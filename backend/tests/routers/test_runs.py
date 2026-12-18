import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import lasio
import numpy as np
import pytest
import segyio
from fastapi.testclient import TestClient

from app.main import create_app
from app.repositories.datasets import DatasetRepository
from app.routers.deps import get_chat_factory, get_repository
from tests.conftest import FakeChat, range_script

REQUEST = {
    "well_id": "WELL-02",
    "dt_curve": "DT",
    "rhob_curve": "RHOB",
    "checkshot_id": "field",
    "wavelet_id": "ricker25_rot30",
    "seismic_id": "synthetic",
}


@pytest.fixture
def client(data_dir: Path) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: DatasetRepository(data_dir)
    inputs = DatasetRepository(data_dir).tie_inputs(*REQUEST.values())
    script = [*range_script(inputs), ("apply_bulk_shift", {"shift_ms": 24})]
    app.dependency_overrides[get_chat_factory] = lambda: lambda: FakeChat(script)
    with TestClient(app) as test_client:
        yield test_client


def finish(
    client: TestClient, request: dict[str, str]
) -> tuple[str, list[dict[str, Any]]]:  # Any: JSON
    run_id = client.post("/runs", json=request).json()["id"]
    for _ in range(100):
        if client.app.state.runs.get(run_id).done:  # type: ignore[attr-defined]
            break
        time.sleep(0.1)
    body = client.get(f"/runs/{run_id}/events").text
    events = [json.loads(x[6:]) for x in body.splitlines() if x.startswith('data: {"')]
    return run_id, events


def test_lists_datasets(client: TestClient) -> None:
    assert [w["id"] for w in client.get("/wells").json()] == ["WELL-01", "WELL-02", "WELL-03"]
    detail = client.get("/wells/WELL-02").json()
    assert detail["dt_curves"] == ["DT", "DT_NOISY"]
    assert detail["rhob_curves"] == ["RHOB", "RHOB_WASHOUT"]
    assert len(client.get("/wavelets").json()) == 4


def test_streams_the_run_and_exports_files(
    client: TestClient, data_dir: Path, tmp_path: Path
) -> None:
    run_id, events = finish(client, REQUEST)

    assert [e["type"] for e in events] == [
        "started",
        "thinking",
        "proposal",
        "tool",
        "thinking",
        "proposal",
        "range",
        "thinking",
        "proposal",
        "candidate",
        "iteration",
        "thinking",
        "proposal",  # the agent chooses to finish
        "finished",
    ]
    assert events[0]["goal"]["target_correlation"] == 0.8
    assert events[6]["type"] == "range"
    assert events[8]["args"] == {"shift_ms": 24}

    def export(name: str) -> Path:
        path = tmp_path / name
        path.write_bytes(client.get(f"/runs/{run_id}/exports/{name}").content)
        return path

    las = lasio.read(str(export("logs_tied.las")))
    assert {"DT", "RHOB", "DT_TIED", "AI", "TWT"} <= set(las.curves.keys())
    with segyio.open(str(export("seismic_trace.sgy")), ignore_geometry=True) as segy:
        assert segy.tracecount == 1
    assert export("seismic_trace.csv").read_text().startswith("twt_ms,seismic,synthetic")

    # The tied checkshot can be imported again and gives the same time-depth relationship.
    upload = {"file": ("tied.txt", export("checkshot_tied.txt").read_bytes())}
    checkshot_id = client.post("/wells/WELL-02/checkshots", files=upload).json()["id"]
    repository = DatasetRepository(data_dir)
    again = repository.tie_inputs(
        "WELL-02", "DT", "RHOB", checkshot_id, "ricker25_rot30", "synthetic"
    )
    np.testing.assert_allclose(again.initial_twt_ms, las["TWT"], atol=1.0)


def test_preview_matches_the_view_the_run_starts_from(client: TestClient) -> None:
    preview = client.get("/preview", params=REQUEST).json()

    _, events = finish(client, REQUEST)

    assert preview == events[0]["view"]


def test_errors_are_explained(client: TestClient) -> None:
    assert client.get("/wells/..%2Ftruth").status_code == 404
    assert client.post("/runs", json={**REQUEST, "dt_curve": "NOPE"}).status_code == 404
    bad = {"file": ("x.txt", b"nothing")}
    response = client.post("/wells/WELL-02/checkshots", files=bad)
    assert response.status_code == 422
    assert "header" in response.json()["detail"]
    assert client.get("/runs/unknown/events").status_code == 404


def test_the_chat_explains_a_finished_tie_from_its_record(client: TestClient) -> None:
    talker = FakeChat([None])
    chats = iter([FakeChat([("apply_bulk_shift", {"shift_ms": 24})]), talker])
    client.app.dependency_overrides[get_chat_factory] = lambda: lambda: next(chats)  # type: ignore[attr-defined]
    run_id, _ = finish(client, REQUEST)
    before = client.app.state.runs.get(run_id).session.metrics()  # type: ignore[attr-defined]

    answer = client.post(
        f"/runs/{run_id}/chat",
        json={
            "question": "Why did you shift?",
            "history": [
                {"role": "user", "content": "Hi"},
                {"role": "assistant", "content": "Hello"},
            ],
        },
    )

    assert answer.status_code == 200
    assert answer.json() == {"reply": "I would rather talk."}
    system, *conversation = talker.seen[0]
    assert "apply_bulk_shift" in system.content
    assert '"shift_ms": 24' in system.content
    assert [m.content for m in conversation] == ["Hi", "Hello", "Why did you shift?"]
    assert client.app.state.runs.get(run_id).session.metrics() == before  # type: ignore[attr-defined]


def test_the_chat_waits_for_the_tie_and_checks_the_question(client: TestClient) -> None:
    assert client.post("/runs/missing/chat", json={"question": "Hi"}).status_code == 404
    run_id, _ = finish(client, REQUEST)

    assert client.post(f"/runs/{run_id}/chat", json={"question": ""}).status_code == 422
    assert client.post(f"/runs/{run_id}/chat", json={"question": "x" * 1001}).status_code == 422
    client.app.state.runs.get(run_id).session.status = None  # type: ignore[attr-defined]
    busy = client.post(f"/runs/{run_id}/chat", json={"question": "Hi"})
    assert busy.status_code == 409
    assert "finished" in busy.json()["detail"]

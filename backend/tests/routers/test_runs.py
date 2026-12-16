import json
import time
from collections.abc import Iterator
from pathlib import Path

import lasio
import numpy as np
import pytest
import segyio
from fastapi.testclient import TestClient

from app.main import create_app
from app.repositories.datasets import DatasetRepository
from app.routers.deps import get_chat_factory, get_repository
from tests.conftest import FakeChat

REQUEST = {
    "well_id": "WELL-02",
    "dt_curve": "DT",
    "rhob_curve": "RHOB",
    "checkshot_id": "field",
    "wavelet_id": "ricker25_rot30",
}


@pytest.fixture
def client(data_dir: Path) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: DatasetRepository(data_dir)
    app.dependency_overrides[get_chat_factory] = lambda: (
        lambda: FakeChat([("apply_bulk_shift", {"shift_ms": 24})])
    )
    with TestClient(app) as test_client:
        yield test_client


def finish(client: TestClient, request: dict[str, str]) -> tuple[str, list[dict[str, object]]]:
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

    assert [e["type"] for e in events] == ["started", "iteration", "finished"]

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
    again = repository.tie_inputs("WELL-02", "DT", "RHOB", checkshot_id, "ricker25_rot30")
    np.testing.assert_allclose(again.initial_twt_ms, las["TWT"], atol=1.0)


def test_errors_are_explained(client: TestClient) -> None:
    assert client.get("/wells/..%2Ftruth").status_code == 404
    assert client.post("/runs", json={**REQUEST, "dt_curve": "NOPE"}).status_code == 404
    bad = {"file": ("x.txt", b"nothing")}
    response = client.post("/wells/WELL-02/checkshots", files=bad)
    assert response.status_code == 422
    assert "header" in response.json()["detail"]
    assert client.get("/runs/unknown/events").status_code == 404

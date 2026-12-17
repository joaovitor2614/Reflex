import io
import re
from collections.abc import Iterator
from pathlib import Path

import lasio
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.repositories import datasets
from app.repositories.datasets import DatasetRepository
from app.routers import datasets as datasets_router
from app.routers.deps import get_repository

REQUEST = {
    "well_id": "WELL-01",
    "dt_curve": "DT",
    "rhob_curve": "RHOB",
    "checkshot_id": "field",
    "wavelet_id": "ricker25",
    "seismic_id": "volume",
}


@pytest.fixture
def repository(tmp_path: Path) -> DatasetRepository:
    return DatasetRepository(tmp_path)


@pytest.fixture
def client(repository: DatasetRepository) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: repository
    with TestClient(app) as test_client:
        yield test_client


def las_bytes(data_dir: Path, *, coordinates: bool = True, version: float = 2.0) -> bytes:
    las = lasio.read(str(data_dir / "wells" / "WELL-01" / "logs.las"))
    if not coordinates:
        del las.well["X"]
        del las.well["Y"]
    buffer = io.StringIO()
    las.write(buffer, version=version)
    return buffer.getvalue().encode()


def import_all(client: TestClient, data_dir: Path) -> None:
    volume = (data_dir / "seismic" / "synthetic.segy").read_bytes()
    assert client.put("/seismic/volume.sgy", content=volume).status_code == 201
    assert client.post("/wells", files={"file": ("a.las", las_bytes(data_dir))}).status_code == 201
    shots = (data_dir / "wells" / "WELL-01" / "checkshots" / "field.txt").read_bytes()
    assert client.post("/wells/WELL-01/checkshots", files={"file": ("field.txt", shots)}).is_success


def test_a_full_dataset_can_be_imported_and_previewed(client: TestClient, data_dir: Path) -> None:
    import_all(client, data_dir)

    assert [s["id"] for s in client.get("/seismic").json()] == ["volume"]
    assert client.get("/wells/WELL-01").json()["dt_curves"] == ["DT", "DT_NOISY"]
    view = client.get("/preview", params=REQUEST).json()
    assert {"time_ms", "seismic", "synthetic", "dt", "metrics"} <= set(view)
    assert "nrms" not in view["metrics"]


def test_a_well_without_coordinates_asks_for_them(client: TestClient, data_dir: Path) -> None:
    file = {"file": ("a.las", las_bytes(data_dir, coordinates=False))}

    refused = client.post("/wells", files=file)

    assert refused.status_code == 422
    assert "Enter X and Y" in refused.json()["detail"]
    accepted = client.post("/wells", files=file, data={"x": "500204", "y": "7000204"})
    assert accepted.status_code == 201


def test_las_version_1_2_is_refused(client: TestClient, data_dir: Path) -> None:
    response = client.post("/wells", files={"file": ("a.las", las_bytes(data_dir, version=1.2))})

    assert response.status_code == 422
    assert "LAS 2.0" in response.json()["detail"]


def test_a_volume_over_the_limit_is_refused_and_not_kept(
    client: TestClient, repository: DatasetRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(datasets, "MAX_SEISMIC_BYTES", 1000)
    monkeypatch.setattr(datasets_router, "MAX_SEISMIC_BYTES", 1000)

    response = client.put("/seismic/big.sgy", content=b"x" * 2000)

    assert response.status_code == 413
    assert repository.seismic_ids() == []
    assert not (repository.root / "seismic").exists()


def test_a_volume_over_the_limit_is_refused_while_streaming(
    client: TestClient, repository: DatasetRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(datasets, "MAX_SEISMIC_BYTES", 1000)

    # No Content-Length, so only the count of received bytes can stop it.
    response = client.put("/seismic/big.sgy", content=iter([b"x" * 600, b"x" * 600]))

    assert response.status_code == 413
    assert list((repository.root / "seismic").iterdir()) == []


def test_a_file_that_is_not_segy_is_refused_and_not_kept(
    client: TestClient, repository: DatasetRepository
) -> None:
    response = client.put("/seismic/bad.sgy", content=b"this is not a SEG-Y file" * 200)

    assert response.status_code == 422
    assert "SEG-Y" in response.json()["detail"]
    assert repository.seismic_ids() == []
    assert list((repository.root / "seismic").iterdir()) == []
    assert client.put("/seismic/volume.txt", content=b"x").status_code == 422


def test_checkshot_options_reach_the_parser(client: TestClient, data_dir: Path) -> None:
    client.post("/wells", files={"file": ("a.las", las_bytes(data_dir))})
    shots = {"file": ("owt.txt", b"MD_M TWT_MS\n400 100\n900 300\n")}

    created = client.post("/wells/WELL-01/checkshots", files=shots, data={"owt": "true"})

    saved = (client.app.dependency_overrides[get_repository]()).checkshot("WELL-01", "owt")  # type: ignore[attr-defined]
    assert created.status_code == 201
    assert list(saved.twt_ms) == [200, 600]
    no_kb = client.post("/wells/WELL-01/checkshots", files=shots, data={"tvdss": "true"})
    assert no_kb.status_code == 422
    assert "KB" in no_kb.json()["detail"]


def test_an_imported_wavelet_is_listed_and_adapts_to_the_seismic(
    client: TestClient, data_dir: Path, repository: DatasetRepository
) -> None:
    import_all(client, data_dir)
    text = "\n".join(f"{3 * i}, {1 - abs(i - 21) / 21:.4f}" for i in range(43)).encode()

    created = client.post("/wavelets", files={"file": ("wavelet_355.txt", text)})

    assert created.json() == {"id": "wavelet_355"}
    assert "wavelet_355" in [w["id"] for w in client.get("/wavelets").json()]
    inputs = repository.tie_inputs("WELL-01", "DT", "RHOB", "field", "wavelet_355", "volume")
    assert len(inputs.wavelet) % 2 == 1
    assert inputs.wavelet.argmax() == len(inputs.wavelet) // 2
    assert re.fullmatch(r"[A-Za-z0-9_-]+", created.json()["id"])


def test_a_wavelet_with_its_own_layout_is_imported_and_stored_normalised(
    client: TestClient, repository: DatasetRepository
) -> None:
    # Seconds, a title line, a header and semicolons: nothing like the default layout.
    text = "Study wavelet\ntime;amplitude\n" + "\n".join(
        f"{0.003 * (i - 10):.3f};{1 - abs(i - 10) / 10:.4f}" for i in range(21)
    )

    created = client.post(
        "/wavelets",
        files={"file": ("study.txt", text.encode())},
        data={"delimiter": "semicolon", "skip_lines": "1"},
    )

    assert created.status_code == 201
    stored = next(w for w in client.get("/wavelets").json() if w["id"] == "study")
    assert stored["time_ms"][0] == -30
    assert stored["time_ms"][-1] == 30
    assert max(stored["samples"]) == 1
    wrong = client.post(
        "/wavelets",
        files={"file": ("study.txt", text.encode())},
        data={"delimiter": "tab", "skip_lines": "1"},
    )
    assert wrong.status_code == 422
    assert "Line 3" in wrong.json()["detail"]


def test_an_unknown_delimiter_or_a_negative_skip_is_refused(client: TestClient) -> None:
    file = {"file": ("w.txt", b"0,1\n3,1\n6,1\n9,1\n12,1\n")}

    assert client.post("/wavelets", files=file, data={"delimiter": "pipe"}).status_code == 422
    assert client.post("/wavelets", files=file, data={"skip_lines": "-1"}).status_code == 422

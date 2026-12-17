from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from app.core.exceptions import InvalidInputError
from app.repositories.datasets import DatasetRepository
from app.well_tie import adjust, io, model
from app.well_tie.baseline import run_baseline
from app.well_tie.config import Checkshot, Limits, TieInputs, TieState

HEADER = "MD_M TWT_MS\n"


def truth(data_dir: Path, well: str = "WELL-02") -> Checkshot:
    return io.parse_checkshot((data_dir / "truth" / f"{well}.txt").read_text("utf-8"), (0, 1e5))


def test_true_tdr_and_wavelet_correlate_well(inputs: TieInputs, data_dir: Path) -> None:
    shots = truth(data_dir)
    exact = replace(inputs, initial_twt_ms=np.interp(inputs.md_m, shots.md_m, shots.twt_ms))

    assert model.evaluate(exact, TieState()).metrics.correlation > 0.85


def test_a_known_shift_is_recovered(inputs: TieInputs) -> None:
    reference = model.evaluate(inputs, TieState()).synthetic
    moved = replace(inputs, seismic=model.shifted(reference, inputs.time_ms, 24.0))

    lag, correlation = model.best_lag(moved, reference, 100)

    assert lag == 24.0
    assert correlation > 0.99


def test_baseline_improves_the_tie(inputs: TieInputs, data_dir: Path) -> None:
    before = model.evaluate(inputs, TieState())
    _, after = run_baseline(inputs)
    shots = truth(data_dir)
    start, end = model.window_limits(inputs)

    def error(twt: np.ndarray) -> float:
        inside = (twt >= start) & (twt <= end)
        expected = np.interp(inputs.md_m[inside], shots.md_m, shots.twt_ms)
        return float(np.sqrt(np.mean((twt[inside] - expected) ** 2)))

    assert after.metrics.correlation > before.metrics.correlation + 0.5
    assert error(after.twt_ms) <= 8 < error(before.twt_ms)


def test_guardrails_reject_large_changes(inputs: TieInputs) -> None:
    limits = Limits()
    far = adjust.shift_bulk(TieState(), 150)
    start, end = model.window_limits(inputs)
    stretched = adjust.add_tie_point(inputs, TieState(), (start + end) / 2, 90)

    assert "time shift" in str(adjust.violation(inputs, far, limits))
    assert "velocity" in str(adjust.violation(inputs, stretched, limits))


def test_tie_point_moves_the_requested_time(inputs: TieInputs) -> None:
    state = adjust.add_tie_point(inputs, TieState(), 800, 10)
    after = model.adjusted_twt(inputs, state)

    assert np.interp(800, inputs.initial_twt_ms, after) == pytest.approx(810, abs=0.2)
    assert after[0] == pytest.approx(inputs.initial_twt_ms[0])
    far = np.abs(inputs.initial_twt_ms - 800) > 2 * adjust.TAPER_MS
    np.testing.assert_allclose(after[far], inputs.initial_twt_ms[far])


def test_tie_points_help_one_at_a_time(inputs: TieInputs) -> None:
    """The agent applies points individually, so a single good point must pay off."""
    state = adjust.shift_bulk(TieState(), 24)
    evaluation = model.evaluate(inputs, state)
    gains = []
    for time, shift in adjust.suggest_tie_points(inputs, evaluation, 5):
        moved = model.evaluate(inputs, adjust.add_tie_point(inputs, state, time, shift))
        gains.append(moved.metrics.correlation - evaluation.metrics.correlation)

    assert max(gains) > 0.02


def test_checkshot_is_read() -> None:
    shots = io.parse_checkshot(f"# well: A\n{HEADER}100 50\n200\t90 # pick\n", (0, 500))

    assert list(shots.md_m) == [100, 200]
    assert list(shots.twt_ms) == [50, 90]


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("100 50\n200 90", "header"),
        ("", "header"),
        (f"{HEADER}100 50", "at least 2"),
        (f"{HEADER}100 50\n200 40", "increase"),
        (f"{HEADER}100 50\n900 90", "at least 2"),
        (f"{HEADER}100 abc", "two numbers"),
        (f"{HEADER}100 nan", "finite"),
    ],
)
def test_invalid_checkshot_is_rejected(text: str, problem: str) -> None:
    with pytest.raises(InvalidInputError, match=problem):
        io.parse_checkshot(text, (0, 500))


def test_upload_never_overwrites(repository: DatasetRepository) -> None:
    content = f"{HEADER}400 300\n900 700\n".encode()

    first = repository.save_checkshot("WELL-01", "../../my shots.txt", content)
    second = repository.save_checkshot("WELL-01", "my shots.txt", content)

    assert (first, second) == ("my_shots", "my_shots_2")
    with pytest.raises(InvalidInputError, match=".txt"):
        repository.save_checkshot("WELL-01", "shots.csv", content)

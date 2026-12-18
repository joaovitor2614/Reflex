"""What the browser needs to draw one version of the tie."""

from dataclasses import asdict
from typing import Any

import numpy as np

from app.well_tie import model
from app.well_tie.config import Array, Evaluation, TieInputs, TieState


def _rounded(values: Array, decimals: int) -> list[float | None]:
    return [None if not np.isfinite(v) else round(float(v), decimals) for v in values]


def build_view(
    inputs: TieInputs, evaluation: Evaluation, state: TieState | None = None
) -> dict[str, Any]:  # Any: JSON
    """Logs and traces on the seismic time axis, limited to the logged interval."""
    state = state or TieState()
    time = inputs.time_ms
    twt = evaluation.twt_ms
    margin = 40.0
    shown = (time >= inputs.initial_twt_ms[0] - margin) & (
        time <= inputs.initial_twt_ms[-1] + margin
    )
    logged = (time >= twt[0]) & (time <= twt[-1])
    window = model.analysis_window(inputs)

    def log(values: Array) -> Array:
        resampled = model.to_time(values, twt, time)
        return np.asarray(np.where(logged, resampled, np.nan)[shown])

    def trace(values: Array) -> Array:
        # Scaled by the RMS in the analysis window, so both traces share a scale.
        return np.asarray(values[shown] / (np.sqrt(np.mean(values[window] ** 2)) or 1))

    step = 40
    return {
        "time_ms": _rounded(time[shown], 0),
        "dt": _rounded(log(inputs.dt_us_m), 1),
        "rhob": _rounded(log(inputs.rhob), 3),
        "ai": _rounded(np.where(logged, evaluation.ai, np.nan)[shown], 0),
        "seismic": _rounded(trace(inputs.seismic), 3),
        "synthetic": _rounded(trace(evaluation.synthetic), 3),
        "tdr": {
            "md_m": _rounded(inputs.md_m[::step], 1),
            "initial_twt_ms": _rounded(inputs.initial_twt_ms[::step], 2),
            "twt_ms": _rounded(twt[::step], 2),
        },
        "window_ms": list(model.window_limits(inputs)),
        "tops": [asdict(top) for top in state.tops],
        "metrics": asdict(evaluation.metrics),
    }

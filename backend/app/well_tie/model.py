"""Convolutional forward model and tie quality metrics."""

import numpy as np

from app.well_tie.config import Array, Evaluation, Metrics, TieInputs, TieState
from app.well_tie.wavelets import rotate_phase

WINDOW_MARGIN_MS = 100.0
MAX_LAG_MS = 40.0


def analysis_window(inputs: TieInputs) -> Array:
    """Boolean mask over the seismic time axis. Fixed, so iterations are comparable."""
    start = max(inputs.initial_twt_ms[0] + WINDOW_MARGIN_MS, inputs.time_ms[0])
    end = min(inputs.initial_twt_ms[-1] - WINDOW_MARGIN_MS, inputs.time_ms[-1])
    return np.asarray((inputs.time_ms >= start) & (inputs.time_ms <= end))


def window_limits(inputs: TieInputs) -> tuple[float, float]:
    times = inputs.time_ms[analysis_window(inputs)]
    return float(times[0]), float(times[-1])


def anchor_curve(inputs: TieInputs, state: TieState) -> tuple[Array, Array]:
    """Local shift as a function of initial time, zero at the ends of the log."""
    times = [float(inputs.initial_twt_ms[0]), *(t for t, _ in state.anchors)]
    shifts = [0.0, *(s for _, s in state.anchors)]
    times.append(float(inputs.initial_twt_ms[-1]))
    shifts.append(0.0)
    return np.array(times), np.array(shifts)


def adjusted_twt(inputs: TieInputs, state: TieState) -> Array:
    times, shifts = anchor_curve(inputs, state)
    local = np.interp(inputs.initial_twt_ms, times, shifts)
    return np.asarray(inputs.initial_twt_ms + state.shift_ms + local, dtype=np.float64)


def velocity_change_pct(inputs: TieInputs, state: TieState) -> float:
    """Largest interval velocity change caused by stretching and squeezing."""
    times, shifts = anchor_curve(inputs, state)
    stretch = 1 + np.diff(shifts) / np.diff(times)
    if np.any(stretch <= 0):
        return float("inf")
    return float(np.max(np.abs(1 / stretch - 1)) * 100)


def to_time(values: Array, twt_ms: Array, time_ms: Array) -> Array:
    """Averages a depth-sampled log into seismic time samples."""
    step = time_ms[1] - time_ms[0]
    fine = time_ms[0] - step / 2 + (np.arange(len(time_ms) * 4) + 0.5) * step / 4
    resampled = np.interp(fine, twt_ms, values)
    return np.asarray(resampled.reshape(len(time_ms), 4).mean(axis=1), dtype=np.float64)


def synthetic_trace(inputs: TieInputs, twt_ms: Array, phase_deg: float) -> tuple[Array, Array]:
    impedance = inputs.rhob * 1e6 / inputs.dt_us_m
    ai = to_time(impedance, twt_ms, inputs.time_ms)
    reflectivity = np.zeros_like(ai)
    reflectivity[1:] = (ai[1:] - ai[:-1]) / (ai[1:] + ai[:-1])
    wavelet = rotate_phase(inputs.wavelet, phase_deg) if phase_deg else inputs.wavelet
    return np.convolve(reflectivity, wavelet, mode="same"), ai


def correlation(a: Array, b: Array) -> float:
    a = a - a.mean()
    b = b - b.mean()
    norm = float(np.sqrt(np.dot(a, a) * np.dot(b, b)))
    return float(np.dot(a, b) / norm) if norm > 0 else 0.0


def shifted(trace: Array, time_ms: Array, shift_ms: float) -> Array:
    """The trace moved later in time by shift_ms."""
    return np.asarray(np.interp(time_ms - shift_ms, time_ms, trace), dtype=np.float64)


def best_lag(inputs: TieInputs, synthetic: Array, max_lag_ms: float) -> tuple[float, float]:
    """Shift of the synthetic that best matches the seismic, and its correlation."""
    window = analysis_window(inputs)
    step = float(inputs.time_ms[1] - inputs.time_ms[0])
    count = int(max_lag_ms // step)
    lags = np.arange(-count, count + 1) * step
    scores = [
        correlation(inputs.seismic[window], shifted(synthetic, inputs.time_ms, lag)[window])
        for lag in lags
    ]
    index = int(np.argmax(scores))
    return float(lags[index]), float(scores[index])


def _residual_phase(seismic: Array, synthetic: Array) -> float:
    angles = np.arange(-90.0, 91.0, 5.0)
    scores = [correlation(seismic, rotate_phase(synthetic, float(a))) for a in angles]
    return float(angles[int(np.argmax(scores))])


def _nrms(a: Array, b: Array) -> float:
    a = a / (np.sqrt(np.mean(a**2)) or 1)
    b = b / (np.sqrt(np.mean(b**2)) or 1)
    return float(100 * np.sqrt(np.mean((a - b) ** 2)))


def evaluate(inputs: TieInputs, state: TieState) -> Evaluation:
    twt = adjusted_twt(inputs, state)
    synthetic, ai = synthetic_trace(inputs, twt, state.phase_deg)
    window = analysis_window(inputs)
    seismic = inputs.seismic[window]
    lag, _ = best_lag(inputs, synthetic, MAX_LAG_MS)
    metrics = Metrics(
        correlation=correlation(seismic, synthetic[window]),
        lag_ms=lag,
        phase_deg=_residual_phase(seismic, synthetic[window]),
        nrms=_nrms(seismic, synthetic[window]),
        velocity_change_pct=velocity_change_pct(inputs, state),
    )
    return Evaluation(twt_ms=twt, synthetic=synthetic, ai=ai, metrics=metrics)

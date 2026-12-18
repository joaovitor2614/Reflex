"""Tie adjustments, their limits, and suggestions computed from the data."""

from dataclasses import replace

import numpy as np

from app.well_tie import model
from app.well_tie.config import Array, Evaluation, Limits, TieInputs, TieState, Top

MIN_POINT_SPACING_MS = 150.0
DTW_BAND_SAMPLES = 8
# A tie point stops having effect this far away from it.
TAPER_MS = 150.0


def shift_bulk(state: TieState, shift_ms: float) -> TieState:
    return replace(state, shift_ms=state.shift_ms + shift_ms)


def rotate(state: TieState, degrees: float) -> TieState:
    return replace(state, phase_deg=(state.phase_deg + degrees + 180) % 360 - 180)


def add_tie_point(inputs: TieInputs, state: TieState, time_ms: float, shift_ms: float) -> TieState:
    """Moves the point currently at time_ms by shift_ms, leaving distant times untouched."""
    current = model.adjusted_twt(inputs, state)
    anchor = float(np.interp(time_ms, current, inputs.initial_twt_ms))
    times, shifts = model.anchor_curve(inputs, state)
    kept = {t: s for t, s in state.anchors if abs(t - anchor) >= MIN_POINT_SPACING_MS / 4}
    # Pin the neighbourhood, unless another point is already closer than the radius.
    for edge in (anchor - TAPER_MS, anchor + TAPER_MS):
        low, high = sorted((anchor, edge))
        if times[0] < edge < times[-1] and not any(low <= t <= high for t in kept):
            kept[edge] = float(np.interp(edge, times, shifts))
    kept[anchor] = float(np.interp(anchor, times, shifts)) + shift_ms
    return replace(state, anchors=tuple(sorted(kept.items())))


def add_top(
    inputs: TieInputs, state: TieState, well_ms: float, seismic_ms: float, iteration: int
) -> TieState:
    """A tie point written as a pair of times: the event at well_ms moves to seismic_ms."""
    moved = add_tie_point(inputs, state, well_ms, seismic_ms - well_ms)
    return replace(moved, tops=(*state.tops, Top(well_ms, seismic_ms, iteration)))


def violation(inputs: TieInputs, state: TieState, limits: Limits) -> str | None:
    """Why a state breaks a guardrail, or None."""
    if abs(state.shift_ms) > limits.max_shift_ms:
        return f"Total time shift would exceed {limits.max_shift_ms:.0f} ms."
    change = model.velocity_change_pct(inputs, state)
    if change > limits.max_velocity_change_pct:
        return (
            f"Interval velocity would change by {change:.1f}%, "
            f"above the {limits.max_velocity_change_pct:.0f}% limit."
        )
    return None


def suggest_bulk_shift(
    inputs: TieInputs, evaluation: Evaluation, state: TieState, limits: Limits
) -> tuple[float, float]:
    room = max(limits.max_shift_ms - abs(state.shift_ms), 0.0)
    return model.best_lag(inputs, evaluation.synthetic, room)


def _dtw_shifts(reference: Array, moving: Array, band: int) -> Array:
    """For each sample of `moving`, the offset (in samples) to its match in `reference`."""
    n = len(moving)
    cost = np.full((n + 1, n + 1), np.inf)
    cost[0, 0] = 0.0
    for i in range(1, n + 1):
        for j in range(max(1, i - band), min(n, i + band) + 1):
            step = min(cost[i - 1, j - 1], cost[i - 1, j], cost[i, j - 1])
            cost[i, j] = (moving[i - 1] - reference[j - 1]) ** 2 + step
    offsets: list[list[int]] = [[] for _ in range(n)]
    i, j = n, n
    while i > 0 and j > 0:
        offsets[i - 1].append(j - i)
        moves = ((i - 1, j - 1), (i - 1, j), (i, j - 1))
        i, j = min(moves, key=lambda move: float(cost[move]))
    return np.array([np.mean(o) if o else 0.0 for o in offsets])


def suggest_tie_points(
    inputs: TieInputs, evaluation: Evaluation, max_points: int
) -> list[tuple[float, float]]:
    """(time_ms, shift_ms) pairs at strong synthetic events, from band-limited DTW."""
    window = model.analysis_window(inputs)
    times = inputs.time_ms[window]
    seismic = inputs.seismic[window] / (np.std(inputs.seismic[window]) or 1)
    synthetic = evaluation.synthetic[window] / (np.std(evaluation.synthetic[window]) or 1)
    step = float(times[1] - times[0])
    raw = _dtw_shifts(seismic, synthetic, DTW_BAND_SAMPLES) * step
    smooth = np.convolve(np.pad(raw, 12, mode="edge"), np.ones(25) / 25, mode="valid")
    margin = int(MIN_POINT_SPACING_MS / 2 / step)
    candidates = sorted(range(margin, len(times) - margin), key=lambda k: -abs(float(synthetic[k])))
    chosen: list[int] = []
    for k in candidates:
        if len(chosen) >= max_points:
            break
        if abs(smooth[k]) < step / 2:
            continue
        if all(abs(times[k] - times[c]) >= MIN_POINT_SPACING_MS for c in chosen):
            chosen.append(k)
    return [(float(times[k]), round(float(smooth[k]), 1)) for k in sorted(chosen)]

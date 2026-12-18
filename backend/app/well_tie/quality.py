"""Where a tie can be trusted: good logs, seismic signal, away from the synthetic's ends."""

import numpy as np
from scipy.ndimage import binary_dilation, median_filter

from app.core.exceptions import InvalidInputError
from app.well_tie import model
from app.well_tie.config import Array, Mask, QualityConfig, RangeCandidate, TieInputs

MAD_TO_SIGMA = 1.4826


def _odd(samples: float) -> int:
    return max(int(samples) // 2 * 2 + 1, 3)


def _spikes(values: Array, window: int, sigma: float) -> Mask:
    residual = values - median_filter(values, size=window, mode="nearest")
    scale = MAD_TO_SIGMA * float(np.median(np.abs(residual - np.median(residual))))
    scale = max(scale, 0.005 * abs(float(np.median(values))))
    return np.asarray(np.abs(residual) > sigma * scale)


def _flat_runs(values: Array, minimum: int) -> Mask:
    flat = np.zeros(len(values), dtype=bool)
    start = 0
    for k in range(1, len(values) + 1):
        if k == len(values) or values[k] != values[start]:
            if k - start >= minimum:
                flat[start:k] = True
            start = k
    return flat


def bad_log_mask(inputs: TieInputs, config: QualityConfig) -> Mask:
    """Depth samples of DT or RHOB that would make a false reflectivity."""
    step = float(inputs.md_m[1] - inputs.md_m[0])
    window = _odd(config.spike_window_m / step)
    bad = np.zeros(len(inputs.md_m), dtype=bool)
    for log in (inputs.dt_us_m, inputs.rhob):
        bad |= _spikes(log, window, config.spike_sigma)
        bad |= _flat_runs(log, config.flat_run_samples)
    trend = median_filter(inputs.rhob, size=_odd(config.washout_window_m / step), mode="nearest")
    bad |= (trend - inputs.rhob) > config.washout_drop
    return np.asarray(binary_dilation(bad, iterations=2))


def low_energy_mask(inputs: TieInputs, config: QualityConfig) -> Mask:
    """Time samples where the seismic has too little energy to be matched."""
    length = max(2 * len(inputs.wavelet), 3)
    power = np.convolve(inputs.seismic**2, np.ones(length) / length, mode="same")
    rms = np.sqrt(power)
    logged = (inputs.time_ms >= inputs.initial_twt_ms[0]) & (
        inputs.time_ms <= inputs.initial_twt_ms[-1]
    )
    return np.asarray(rms < config.energy_fraction * float(np.median(rms[logged])))


def wavelet_ms(inputs: TieInputs) -> float:
    return float(len(inputs.wavelet) * (inputs.time_ms[1] - inputs.time_ms[0]))


def min_length_ms(inputs: TieInputs, config: QualityConfig) -> float:
    return max(config.min_range_ms, config.min_range_wavelets * wavelet_ms(inputs))


def _usable_extent(inputs: TieInputs, config: QualityConfig) -> tuple[float, float]:
    edge = config.edge_wavelets * wavelet_ms(inputs)
    return (
        max(float(inputs.initial_twt_ms[0]) + edge, float(inputs.time_ms[0])),
        min(float(inputs.initial_twt_ms[-1]) - edge, float(inputs.time_ms[-1])),
    )


def _bad_time(inputs: TieInputs, config: QualityConfig) -> Mask:
    logs = model.to_time(
        bad_log_mask(inputs, config).astype(np.float64), inputs.initial_twt_ms, inputs.time_ms
    )
    return np.asarray((logs > 0) | low_energy_mask(inputs, config))


def _bad_fraction(bad: Mask, mask: Mask) -> float:
    return float(np.mean(bad[mask])) if mask.any() else 1.0


def candidate_ranges(inputs: TieInputs, config: QualityConfig) -> list[RangeCandidate]:
    """Stretches that pass the four criteria, longest first."""
    time = inputs.time_ms
    step = float(time[1] - time[0])
    low, high = _usable_extent(inputs, config)
    bad = _bad_time(inputs, config)
    good = (time >= low) & (time <= high) & ~bad
    gap = max(int(config.merge_gap_ms / step), 1)
    runs: list[list[int]] = []
    for k in np.flatnonzero(good):
        if runs and k - runs[-1][1] <= gap:
            runs[-1][1] = int(k)
        else:
            runs.append([int(k), int(k)])
    found = []
    for first, last in runs:
        inside = (time >= time[first]) & (time <= time[last])
        found.append(
            RangeCandidate(float(time[first]), float(time[last]), _bad_fraction(bad, inside))
        )
    minimum = min_length_ms(inputs, config)
    usable = [
        c for c in found if c.length_ms >= minimum and c.bad_fraction <= config.max_bad_fraction
    ]
    return sorted(usable, key=lambda c: -c.length_ms)[: config.max_candidates]


def validate_range(
    inputs: TieInputs, top_ms: float, bottom_ms: float, config: QualityConfig
) -> tuple[float, float]:
    """The range the code accepts: cut to the usable interval, long enough and clean enough."""
    if top_ms >= bottom_ms:
        raise InvalidInputError("top_ms must be smaller than bottom_ms.")
    low, high = _usable_extent(inputs, config)
    time = inputs.time_ms
    top, bottom = max(top_ms, low), min(bottom_ms, high)
    inside = (time >= top) & (time <= bottom)
    minimum = min_length_ms(inputs, config)
    if bottom - top < minimum:
        raise InvalidInputError(
            f"The range must be at least {minimum:.0f} ms long inside {low:.0f} to {high:.0f} ms."
        )
    if _bad_fraction(_bad_time(inputs, config), inside) > config.max_bad_fraction:
        raise InvalidInputError(
            "This range has too much bad log or weak seismic. Call suggest_tie_range."
        )
    return float(time[inside][0]), float(time[inside][-1])

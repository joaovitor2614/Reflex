"""Time-depth relationships."""

import numpy as np

from app.well_tie.config import Array, Checkshot


def integrate_sonic(md_m: Array, dt_us_m: Array) -> Array:
    """Two-way time in ms, starting at zero at the first sample."""
    steps = 2 * 0.5 * (dt_us_m[1:] + dt_us_m[:-1]) * np.diff(md_m) / 1000
    return np.concatenate([[0.0], np.cumsum(steps)])


def initial_tdr(md_m: Array, dt_us_m: Array, checkshot: Checkshot) -> Array:
    """Integrated sonic with its drift corrected to pass through the checkshot."""
    sonic = integrate_sonic(md_m, dt_us_m)
    drift = checkshot.twt_ms - np.interp(checkshot.md_m, md_m, sonic)
    return np.asarray(sonic + np.interp(md_m, checkshot.md_m, drift), dtype=np.float64)


def sonic_from_tdr(md_m: Array, twt_ms: Array) -> Array:
    """Slowness (us/m) consistent with a time-depth relationship."""
    return np.asarray(np.gradient(twt_ms, md_m) * 1000 / 2, dtype=np.float64)

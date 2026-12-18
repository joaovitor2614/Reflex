"""Types of the scientific core."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]
Mask = NDArray[np.bool_]

Delimiter = Literal["auto", "tab", "space", "comma", "semicolon"]


@dataclass(frozen=True)
class TextFormat:
    """How a two-column text file is laid out. `auto` splits on spaces, commas and semicolons."""

    delimiter: Delimiter = "auto"
    # Lines at the top to ignore, such as a header or a description. Counted from 1 as in an editor.
    skip_lines: int = 0


DEFAULT_TEXT_FORMAT = TextFormat()


@dataclass(frozen=True)
class Checkshot:
    md_m: Array
    twt_ms: Array


@dataclass(frozen=True)
class SegyIndex:
    """Where every trace of a volume is, in the coordinates of its trace headers."""

    x: Array
    y: Array


@dataclass(frozen=True)
class TieInputs:
    """Everything one tie needs. Logs are regularly sampled in depth."""

    md_m: Array
    dt_us_m: Array
    rhob: Array
    initial_twt_ms: Array
    seismic: Array
    time_ms: Array
    wavelet: Array
    # The tie range chosen for this run. None means the default window.
    window_ms: tuple[float, float] | None = None


@dataclass(frozen=True)
class Top:
    """A control point: the event at `well_ms` on the synthetic belongs at `seismic_ms`."""

    well_ms: float
    seismic_ms: float
    # The agent step that set it, which also picks its color in the browser.
    iteration: int


@dataclass(frozen=True)
class TieState:
    """Adjustments applied on top of the initial time-depth relationship."""

    shift_ms: float = 0.0
    # (time on the initial TDR, extra local shift), sorted by time.
    anchors: tuple[tuple[float, float], ...] = ()
    phase_deg: float = 0.0
    tops: tuple[Top, ...] = ()


@dataclass(frozen=True)
class Metrics:
    correlation: float
    lag_ms: float
    phase_deg: float
    velocity_change_pct: float


@dataclass(frozen=True)
class Evaluation:
    twt_ms: Array
    synthetic: Array
    ai: Array
    metrics: Metrics


@dataclass(frozen=True)
class Limits:
    max_shift_ms: float = 100.0
    max_velocity_change_pct: float = 10.0


@dataclass(frozen=True)
class WaveletSpec:
    id: str
    name: str


@dataclass(frozen=True)
class QualityConfig:
    """Thresholds that decide where a tie can be trusted."""

    # A sample is a spike when it departs from its running median by this many robust sigmas.
    spike_sigma: float = 6.0
    spike_window_m: float = 5.0
    # Density this far below its running median over `washout_window_m` is a washout (g/cm3).
    washout_drop: float = 0.2
    washout_window_m: float = 300.0
    # Constant values for this many samples are filled or extrapolated, not measured.
    flat_run_samples: int = 10
    # Seismic RMS below this fraction of its median is noise, not signal.
    energy_fraction: float = 0.35
    # Each end of the logged interval loses this share of the wavelet length.
    edge_wavelets: float = 0.5
    min_range_ms: float = 300.0
    min_range_wavelets: float = 4.0
    # Gaps shorter than this are bridged when joining good stretches.
    merge_gap_ms: float = 20.0
    max_bad_fraction: float = 0.1
    max_candidates: int = 5


@dataclass(frozen=True)
class RangeCandidate:
    top_ms: float
    bottom_ms: float
    bad_fraction: float

    @property
    def length_ms(self) -> float:
        return self.bottom_ms - self.top_ms

"""Types of the scientific core."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]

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


@dataclass(frozen=True)
class TieState:
    """Adjustments applied on top of the initial time-depth relationship."""

    shift_ms: float = 0.0
    # (time on the initial TDR, extra local shift), sorted by time.
    anchors: tuple[tuple[float, float], ...] = ()
    phase_deg: float = 0.0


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

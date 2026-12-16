"""Wavelets offered for the convolutional model, centred on time zero."""

from dataclasses import dataclass

import numpy as np
from scipy.signal import hilbert

from app.well_tie.types import Array

SAMPLE_MS = 4.0
HALF_LENGTH_MS = 64.0


@dataclass(frozen=True)
class WaveletSpec:
    id: str
    name: str


SPECS = (
    WaveletSpec("ricker25", "Ricker 25 Hz"),
    WaveletSpec("ricker35", "Ricker 35 Hz"),
    WaveletSpec("ormsby", "Ormsby 5-10-40-50 Hz"),
    WaveletSpec("ricker25_rot30", "Ricker 25 Hz, 30 degree phase"),
)


def rotate_phase(signal: Array, degrees: float) -> Array:
    radians = np.deg2rad(degrees)
    padded = np.pad(signal, len(signal))
    analytic = hilbert(padded)
    rotated = np.real(analytic) * np.cos(radians) - np.imag(analytic) * np.sin(radians)
    return np.asarray(rotated[len(signal) : -len(signal)], dtype=np.float64)


def ricker(t_s: Array, peak_hz: float) -> Array:
    a = (np.pi * peak_hz * t_s) ** 2
    return np.asarray((1 - 2 * a) * np.exp(-a), dtype=np.float64)


def ormsby(t_s: Array, f1: float, f2: float, f3: float, f4: float) -> Array:
    def term(f: float) -> Array:
        return np.asarray((np.pi * f) ** 2 * np.sinc(f * t_s) ** 2, dtype=np.float64)

    w = (term(f4) - term(f3)) / (np.pi * (f4 - f3)) - (term(f2) - term(f1)) / (np.pi * (f2 - f1))
    return np.asarray(w / np.abs(w).max(), dtype=np.float64)


def make_wavelet(wavelet_id: str, sample_ms: float = SAMPLE_MS) -> Array:
    n = int(HALF_LENGTH_MS / sample_ms)
    t_s = np.arange(-n, n + 1, dtype=np.float64) * sample_ms / 1000
    if wavelet_id == "ricker25":
        return ricker(t_s, 25)
    if wavelet_id == "ricker35":
        return ricker(t_s, 35)
    if wavelet_id == "ormsby":
        return ormsby(t_s, 5, 10, 40, 50)
    if wavelet_id == "ricker25_rot30":
        return rotate_phase(ricker(t_s, 25), 30)
    raise KeyError(wavelet_id)

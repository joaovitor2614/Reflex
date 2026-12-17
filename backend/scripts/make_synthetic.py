"""Writes a synthetic 3D survey, three wells and their checkshots, with ground truth.

Wells and traces carry X/Y coordinates, as real files do; the well is a few metres off its trace.

Usage: python -m scripts.make_synthetic [--if-missing]
The truth/ folder is for tests only; the application never reads it.
"""

import argparse
from pathlib import Path

import lasio
import numpy as np
import segyio

from app.settings.loader import get_settings
from app.well_tie.config import Array
from app.well_tie.io import format_checkshot
from app.well_tie.wavelets import make_wavelet

SEED = 7
ILINES = np.arange(100, 130)
XLINES = np.arange(200, 230)
TIME_MS = np.arange(0.0, 1804.0, 4.0)
DZ = 0.5
DEPTH = np.arange(0.0, 2300.0 + DZ, DZ)
LOG_TOP, LOG_BASE = 300.0, 2000.0
TRUE_WAVELET = "ricker25_rot30"
NOISE_RATIO = 0.18
X0, Y0, BIN_M = 500_000.0, 7_000_000.0, 25.0
WELL_OFFSET_M = 4.0
SCALAR = -100  # coordinates are stored multiplied by 100
SEISMIC_NAME = "synthetic"
# well id -> (inline, crossline, checkshot time error in ms)
WELLS = {"WELL-01": (108, 208, 22.0), "WELL-02": (115, 220, -28.0), "WELL-03": (123, 212, 14.0)}


def coordinates(iline: int, xline: int) -> tuple[float, float]:
    return X0 + BIN_M * (iline - ILINES[0]), Y0 + BIN_M * (xline - XLINES[0])


class Earth:
    """Layered model whose interfaces undulate gently across the survey."""

    def __init__(self, rng: np.random.Generator) -> None:
        tops = [0.0]
        while tops[-1] < DEPTH[-1] + 100:
            tops.append(tops[-1] + rng.uniform(10, 55))
        self.tops = np.array(tops)
        middle = (self.tops[:-1] + self.tops[1:]) / 2
        self.vp = 1800 + 0.75 * middle + rng.normal(0, 220, len(middle))
        self.rho = 0.31 * self.vp**0.25 + rng.normal(0, 0.07, len(middle))

    def column(self, iline: int, xline: int) -> tuple[Array, Array]:
        relief = 18 * np.sin((iline - 100) / 9) + 14 * np.cos((xline - 200) / 7)
        layer = np.searchsorted(self.tops, DEPTH - relief * DEPTH / DEPTH[-1], side="right") - 1
        layer = np.clip(layer, 0, len(self.vp) - 1)
        return self.vp[layer], self.rho[layer]


def true_twt(vp: Array) -> Array:
    return np.concatenate([[0.0], np.cumsum(2 * DZ / vp[1:] * 1000)])


def seismic_trace(vp: Array, rho: Array) -> Array:
    """Modelled on a 1 ms grid, finer than the 4 ms used to tie."""
    fine = np.arange(0.0, TIME_MS[-1] + 1, 1.0)
    ai = np.interp(fine, true_twt(vp), vp * rho)
    reflectivity = np.zeros_like(ai)
    reflectivity[1:] = (ai[1:] - ai[:-1]) / (ai[1:] + ai[:-1])
    trace = np.convolve(reflectivity, make_wavelet(TRUE_WAVELET, 1.0), mode="same")
    return trace[:: int(TIME_MS[1])]


def write_seismic(path: Path, earth: Earth, rng: np.random.Generator) -> None:
    cube = np.array(
        [[seismic_trace(*earth.column(int(i), int(x))) for x in XLINES] for i in ILINES]
    )
    cube += rng.normal(0, NOISE_RATIO * cube.std(), cube.shape)
    spec = segyio.spec()
    spec.format = 5
    spec.sorting = segyio.TraceSortingFormat.INLINE_SORTING
    spec.samples = TIME_MS
    spec.ilines = ILINES
    spec.xlines = XLINES
    with segyio.create(str(path), spec) as segy:
        segy.bin[segyio.BinField.Interval] = int(TIME_MS[1] * 1000)
        for i, iline in enumerate(ILINES):
            for x, xline in enumerate(XLINES):
                index = i * len(XLINES) + x
                x_m, y_m = coordinates(int(iline), int(xline))
                segy.header[index] = {
                    segyio.TraceField.INLINE_3D: int(iline),
                    segyio.TraceField.CROSSLINE_3D: int(xline),
                    segyio.TraceField.SourceGroupScalar: SCALAR,
                    segyio.TraceField.CDP_X: round(x_m * -SCALAR),
                    segyio.TraceField.CDP_Y: round(y_m * -SCALAR),
                    segyio.TraceField.TRACE_SAMPLE_COUNT: len(TIME_MS),
                    segyio.TraceField.TRACE_SAMPLE_INTERVAL: int(TIME_MS[1] * 1000),
                }
                segy.trace[index] = cube[i, x].astype(np.float32)


def write_well(root: Path, well_id: str, earth: Earth, rng: np.random.Generator) -> None:
    iline, xline, error_ms = WELLS[well_id]
    vp, rho = earth.column(iline, xline)
    twt = true_twt(vp)
    logged = (DEPTH >= LOG_TOP) & (DEPTH <= LOG_BASE)
    md = DEPTH[logged]
    n = len(md)

    drift = 1 + 0.025 + 0.02 * np.sin(md / 260)
    dt = 1e6 / vp[logged] * drift + rng.normal(0, 2.0, n)
    rhob = rho[logged] + rng.normal(0, 0.015, n)
    dt_noisy = dt + rng.normal(0, 14.0, n)
    dt_noisy[rng.choice(n, 40, replace=False)] += 120
    rhob_washout = rhob.copy()
    for start in rng.choice(n - 120, 5, replace=False):
        rhob_washout[start : start + 80] -= 0.25

    las = lasio.LASFile()
    las.well["WELL"] = lasio.HeaderItem("WELL", value=well_id)
    x_m, y_m = coordinates(iline, xline)
    las.well["X"] = lasio.HeaderItem("X", unit="M", value=x_m + WELL_OFFSET_M, descr="X")
    las.well["Y"] = lasio.HeaderItem("Y", unit="M", value=y_m + WELL_OFFSET_M, descr="Y")
    las.append_curve("DEPT", md, unit="M", descr="Measured depth, vertical well")
    las.append_curve("DT", dt, unit="US/M", descr="Sonic")
    las.append_curve("DT_NOISY", dt_noisy, unit="US/M", descr="Sonic with noise and spikes")
    las.append_curve("RHOB", rhob, unit="G/C3", descr="Bulk density")
    las.append_curve("RHOB_WASHOUT", rhob_washout, unit="G/C3", descr="Density with washouts")

    folder = root / "wells" / well_id
    (folder / "checkshots").mkdir(parents=True, exist_ok=True)
    with (folder / "logs.las").open("w", encoding="utf-8") as handle:
        las.write(handle, version=2.0)

    shots = np.arange(LOG_TOP + 50, LOG_BASE, 200.0)
    measured = np.interp(shots, DEPTH, twt) + error_ms + rng.normal(0, 2.0, len(shots))
    # Two badly picked levels, so that a bulk shift alone cannot solve the tie.
    measured[3] += 16.0
    measured[6] -= 14.0
    (folder / "checkshots" / "field.txt").write_text(
        format_checkshot(well_id, shots, measured), encoding="utf-8"
    )
    (root / "truth" / f"{well_id}.txt").write_text(
        format_checkshot(well_id, md[::20], np.interp(md[::20], DEPTH, twt)), encoding="utf-8"
    )


def generate(root: Path) -> None:
    rng = np.random.default_rng(SEED)
    earth = Earth(rng)
    (root / "truth").mkdir(parents=True, exist_ok=True)
    for well_id in WELLS:
        write_well(root, well_id, earth, rng)
    (root / "seismic").mkdir(parents=True, exist_ok=True)
    write_seismic(root / "seismic" / f"{SEISMIC_NAME}.segy", earth, rng)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--if-missing", action="store_true")
    args = parser.parse_args()
    target = get_settings().data_dir
    if not (args.if_missing and (target / "seismic" / f"{SEISMIC_NAME}.segy").exists()):
        generate(target)

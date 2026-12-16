"""LAS, SEG-Y and checkshot files."""

import io
from pathlib import Path

import lasio
import numpy as np
import segyio

from app.core.exceptions import InvalidInputError
from app.well_tie.config import Array, Checkshot

FEET_PER_METRE = 3.28084
CHECKSHOT_COLUMNS = ["MD_M", "TWT_MS"]


def parse_checkshot(text: str, md_range: tuple[float, float]) -> Checkshot:
    header_seen = False
    rows: list[tuple[float, float]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        fields = line.split("#", 1)[0].split()
        if not fields:
            continue
        if not header_seen:
            if [f.upper() for f in fields] != CHECKSHOT_COLUMNS:
                raise InvalidInputError(f"Line {number}: expected the header 'MD_M TWT_MS'.")
            header_seen = True
            continue
        try:
            md, twt = (float(f) for f in fields)
        except ValueError:
            raise InvalidInputError(f"Line {number}: expected two numbers, MD and TWT.") from None
        if not (np.isfinite(md) and np.isfinite(twt)):
            raise InvalidInputError(f"Line {number}: values must be finite.")
        if not md_range[0] <= md <= md_range[1]:
            raise InvalidInputError(
                f"Line {number}: MD {md} is outside the logs "
                f"({md_range[0]:.0f} to {md_range[1]:.0f} m)."
            )
        if rows and (md <= rows[-1][0] or twt <= rows[-1][1]):
            raise InvalidInputError(f"Line {number}: MD and TWT must both increase.")
        rows.append((md, twt))
    if not header_seen:
        raise InvalidInputError("Missing the header 'MD_M TWT_MS'.")
    if len(rows) < 2:
        raise InvalidInputError("A checkshot needs at least 2 points.")
    data = np.array(rows)
    return Checkshot(md_m=data[:, 0], twt_ms=data[:, 1])


def format_checkshot(well_id: str, md_m: Array, twt_ms: Array) -> str:
    lines = [f"# well: {well_id}", "# datum: MSL", "MD_M      TWT_MS"]
    lines += [f"{md:<10.2f}{twt:.3f}" for md, twt in zip(md_m, twt_ms, strict=True)]
    return "\n".join(lines) + "\n"


def read_las(path: Path) -> lasio.LASFile:
    return lasio.read(str(path))


def curve_si(las: lasio.LASFile, mnemonic: str) -> Array:
    """A sonic curve in us/m or a density curve in g/cm3, with gaps interpolated."""
    curve = las.curves[mnemonic]
    values = np.asarray(curve.data, dtype=np.float64)
    unit = str(curve.unit).upper()
    if unit in ("US/F", "US/FT"):
        values = values * FEET_PER_METRE
    elif unit == "K/M3":
        values = values / 1000
    elif unit not in ("US/M", "G/C3", "G/CM3"):
        raise InvalidInputError(f"Curve {mnemonic} has an unsupported unit: {curve.unit!r}.")
    valid = np.isfinite(values) & (values > 0)
    if valid.sum() < 2:
        raise InvalidInputError(f"Curve {mnemonic} has no usable samples.")
    md = np.asarray(las.index, dtype=np.float64)
    return np.asarray(np.interp(md, md[valid], values[valid]), dtype=np.float64)


def read_trace(path: Path, iline: int, xline: int) -> tuple[Array, Array]:
    with segyio.open(str(path), "r") as segy:
        ilines = list(segy.ilines)
        xlines = list(segy.xlines)
        if iline not in ilines or xline not in xlines:
            raise InvalidInputError("The well is outside the seismic volume.")
        index = ilines.index(iline) * len(xlines) + xlines.index(xline)
        trace = np.asarray(segy.trace[index], dtype=np.float64)
        time = np.asarray(segy.samples, dtype=np.float64)
    return trace, time


def write_trace_segy(path: Path, trace: Array, time_ms: Array, iline: int, xline: int) -> None:
    spec = segyio.spec()
    spec.format = 5
    spec.samples = time_ms
    spec.tracecount = 1
    with segyio.create(str(path), spec) as segy:
        segy.bin[segyio.BinField.Interval] = int(round((time_ms[1] - time_ms[0]) * 1000))
        segy.header[0] = {
            segyio.TraceField.INLINE_3D: iline,
            segyio.TraceField.CROSSLINE_3D: xline,
            segyio.TraceField.TRACE_SAMPLE_COUNT: len(time_ms),
        }
        segy.trace[0] = trace.astype(np.float32)


def write_las_text(las: lasio.LASFile) -> str:
    buffer = io.StringIO()
    las.write(buffer, version=2.0)
    return buffer.getvalue()

"""LAS, SEG-Y, checkshot and wavelet files."""

import io
import re
from pathlib import Path

import lasio
import numpy as np
import segyio
from scipy.spatial import cKDTree

from app.core.exceptions import InvalidInputError
from app.well_tie.config import (
    DEFAULT_TEXT_FORMAT,
    Array,
    Checkshot,
    SegyIndex,
    TextFormat,
)

FEET_PER_METRE = 3.28084
CHECKSHOT_COLUMNS = ["MD_M", "TWT_MS"]
DT_UNITS = ("US/M", "US/F", "US/FT")
RHOB_UNITS = ("G/C3", "G/CM3", "K/M3")
FEET_UNITS = ("F", "FT", "FEET")
SECOND_UNITS = ("S", "SEC", "SECS", "SECOND", "SECONDS")

X_NAMES = ("X", "XCOORD", "X_COORD", "X_LO", "XCOORDINATE", "EASTING", "EAST")
Y_NAMES = ("Y", "YCOORD", "Y_COORD", "Y_LO", "YCOORDINATE", "NORTHING", "NORTH")
KB_NAMES = ("EKB", "KB", "EKBE", "EREF")
CHECKSHOT_DEPTH_NAMES = ("MD", "MD_M", "DEPT", "DEPTH", "TVDSS", "TVD")
CHECKSHOT_TIME_NAMES = ("TWT", "TWT_MS", "ETIM", "TIME", "TWTT")
SEGY_COORDINATES = (
    (segyio.TraceField.CDP_X, segyio.TraceField.CDP_Y),
    (segyio.TraceField.SourceX, segyio.TraceField.SourceY),
    (segyio.TraceField.GroupX, segyio.TraceField.GroupY),
)
SEGY_HEADER_BYTES = 3600
SEGY_TRACE_HEADER_BYTES = 240
SEGY_BYTES_PER_SAMPLE = {1: 4, 2: 4, 3: 2, 5: 4, 8: 1}  # by data format code
MIN_WAVELET_SAMPLES = 5
DELIMITERS = {"tab": "\t", "comma": ",", "semicolon": ";"}
SPACING_SAMPLE = 2000
SPACING_TOLERANCE = 2.0


def _read_las_text(text: str) -> lasio.LASFile:
    try:
        return lasio.read(io.StringIO(text))
    except Exception as error:  # lasio raises many types for malformed input
        raise InvalidInputError(f"The LAS file could not be read: {error}") from None


def read_las(path: Path) -> lasio.LASFile:
    return lasio.read(str(path))


def parse_well_las(text: str) -> lasio.LASFile:
    """A LAS 2.0 well, checked before it is stored."""
    las = _read_las_text(text)
    try:
        version = float(las.version["VERS"].value)
    except KeyError, ValueError, TypeError:
        raise InvalidInputError("The LAS file has no readable version (VERS).") from None
    if version != 2.0:
        raise InvalidInputError(f"Only LAS 2.0 is supported; this file is {version:g}.")
    if not len(las.curves):
        raise InvalidInputError("The LAS file has no curves.")
    if str(las.curves[0].unit).upper() in FEET_UNITS:
        raise InvalidInputError("The depth must be in metres; this file is in feet.")
    depth = np.asarray(las.index, dtype=np.float64)
    if len(depth) < 2 or not np.all(np.diff(depth) > 0):
        raise InvalidInputError("The depth of the LAS file must be increasing.")
    if not dt_curves(las) or not rhob_curves(las):
        raise InvalidInputError(
            "The LAS file needs a sonic curve (US/M or US/F) and a density curve (G/CM3 or K/M3)."
        )
    return las


def _curves_with_units(las: lasio.LASFile, units: tuple[str, ...]) -> list[str]:
    return [c.mnemonic for c in las.curves if str(c.unit).upper() in units]


def dt_curves(las: lasio.LASFile) -> list[str]:
    return _curves_with_units(las, DT_UNITS)


def rhob_curves(las: lasio.LASFile) -> list[str]:
    return _curves_with_units(las, RHOB_UNITS)


def _header_number(las: lasio.LASFile, names: tuple[str, ...]) -> float | None:
    for item in [*las.well, *las.params]:
        if str(item.mnemonic).upper() in names:
            try:
                value = float(item.value)
            except ValueError, TypeError:
                continue
            if np.isfinite(value):
                return value
    return None


def well_position(las: lasio.LASFile) -> tuple[float, float] | None:
    x, y = _header_number(las, X_NAMES), _header_number(las, Y_NAMES)
    return (x, y) if x is not None and y is not None else None


def kb_elevation(las: lasio.LASFile) -> float | None:
    return _header_number(las, KB_NAMES)


def _validate_rows(rows: list[tuple[int, float, float]], where: str) -> None:
    for number, md, twt in rows:
        if not (np.isfinite(md) and np.isfinite(twt)):
            raise InvalidInputError(f"{where} {number}: values must be finite.")
    for (_, md0, twt0), (number, md, twt) in zip(rows, rows[1:], strict=False):
        if md <= md0 or twt <= twt0:
            raise InvalidInputError(f"{where} {number}: MD and TWT must both increase.")


def _fields(line: str, text_format: TextFormat) -> list[str]:
    """The values of one line, without its `#` comment."""
    content = line.split("#", 1)[0]
    if text_format.delimiter == "auto":
        return content.replace(",", " ").replace(";", " ").split()
    if text_format.delimiter == "space":
        return content.split()
    return [f.strip() for f in content.split(DELIMITERS[text_format.delimiter]) if f.strip()]


def _text_rows(text: str, text_format: TextFormat) -> list[tuple[int, float, float]]:
    # Skipped lines are expected to hold the header, so it is only required when none are skipped.
    header_seen = text_format.skip_lines > 0
    rows: list[tuple[int, float, float]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if number <= text_format.skip_lines:
            continue
        fields = _fields(line, text_format)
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
        rows.append((number, md, twt))
    if not header_seen:
        raise InvalidInputError("Missing the header 'MD_M TWT_MS'.")
    _validate_rows(rows, "Line")
    return rows


def _las_rows(text: str) -> list[tuple[int, float, float]]:
    """Depth and time from a LAS file such as a TDR exported from an interpretation tool."""
    las = _read_las_text(text)
    names = {c.mnemonic.upper(): c for c in las.curves}
    depth = next((names[n] for n in CHECKSHOT_DEPTH_NAMES if n in names), None)
    time = next((names[n] for n in CHECKSHOT_TIME_NAMES if n in names), None)
    if depth is None or time is None:
        raise InvalidInputError(
            "Could not find the depth and time curves. Expected a depth curve "
            f"({', '.join(CHECKSHOT_DEPTH_NAMES)}) and a time curve "
            f"({', '.join(CHECKSHOT_TIME_NAMES)})."
        )
    if str(depth.unit).upper() in FEET_UNITS:
        raise InvalidInputError("The depth must be in metres; this file is in feet.")
    scale = 1000.0 if str(time.unit).upper() in SECOND_UNITS else 1.0
    pairs = zip(
        np.asarray(depth.data, dtype=np.float64),
        np.asarray(time.data, dtype=np.float64) * scale,
        strict=True,
    )
    rows = [(i, float(md), float(t)) for i, (md, t) in enumerate(pairs, start=1)]
    rows = [row for row in rows if np.isfinite(row[1]) and np.isfinite(row[2])]
    _validate_rows(rows, "Sample")
    return rows


def parse_checkshot(
    text: str,
    md_range: tuple[float, float],
    *,
    owt: bool = False,
    kb_m: float = 0.0,
    text_format: TextFormat = DEFAULT_TEXT_FORMAT,
) -> Checkshot:
    """A checkshot as MD in metres and two-way time in ms, inside the logged interval.

    `owt` doubles the time; `kb_m` is added to the depth, to turn TVDSS into MD.
    Points outside the logged interval are dropped. `text_format` applies to a text file, not a LAS.
    """
    is_las = re.search(r"^\s*~V", text, flags=re.MULTILINE | re.IGNORECASE) is not None
    rows = _las_rows(text) if is_las else _text_rows(text, text_format)
    factor = 2.0 if owt else 1.0
    points = [(md + kb_m, twt * factor) for _, md, twt in rows]
    inside = [(md, twt) for md, twt in points if md_range[0] <= md <= md_range[1]]
    if len(inside) < 2:
        raise InvalidInputError(
            f"A checkshot needs at least 2 points inside the logs "
            f"({md_range[0]:.0f} to {md_range[1]:.0f} m); this one has {len(inside)}."
        )
    data = np.array(inside)
    return Checkshot(md_m=data[:, 0], twt_ms=data[:, 1])


def format_checkshot(well_id: str, md_m: Array, twt_ms: Array) -> str:
    lines = [f"# well: {well_id}", "# datum: MSL", "MD_M      TWT_MS"]
    lines += [f"{md:<10.2f}{twt:.3f}" for md, twt in zip(md_m, twt_ms, strict=True)]
    return "\n".join(lines) + "\n"


def parse_wavelet(text: str, text_format: TextFormat = DEFAULT_TEXT_FORMAT) -> tuple[Array, Array]:
    """Time in ms and amplitude from two columns, with or without a header line."""
    times: list[float] = []
    amplitudes: list[float] = []
    header_skipped = False
    for number, line in enumerate(text.splitlines(), start=1):
        if number <= text_format.skip_lines:
            continue
        fields = _fields(line, text_format)
        if not fields:
            continue
        try:
            values = [float(f) for f in fields]
        except ValueError:
            if not times and not header_skipped:
                header_skipped = True
                continue
            raise InvalidInputError(
                f"Line {number}: expected two numbers, time and amplitude."
            ) from None
        if len(values) != 2 or not all(np.isfinite(values)):
            raise InvalidInputError(f"Line {number}: expected two numbers, time and amplitude.")
        if times and values[0] <= times[-1]:
            raise InvalidInputError(f"Line {number}: time must increase.")
        times.append(values[0])
        amplitudes.append(values[1])
    if len(times) < MIN_WAVELET_SAMPLES:
        raise InvalidInputError(f"A wavelet needs at least {MIN_WAVELET_SAMPLES} samples.")
    time = np.array(times)
    if not np.allclose(np.diff(time), np.diff(time)[0], rtol=0.01):
        raise InvalidInputError("The wavelet samples are not evenly spaced in time.")
    if np.max(np.abs(time)) < 1:  # seconds
        time = time * 1000
    return time, np.array(amplitudes)


def format_wavelet(time_ms: Array, amplitude: Array) -> str:
    """The wavelet as it is stored: comma separated, time in ms, whatever the file looked like."""
    lines = ["time_ms,amplitude"]
    lines += [f"{round(float(t), 6)},{float(a)!r}" for t, a in zip(time_ms, amplitude, strict=True)]
    return "\n".join(lines) + "\n"


def resample_wavelet(time_ms: Array, amplitude: Array, step_ms: float) -> Array:
    """The wavelet on the seismic sampling, centred on time zero with an odd length.

    Without negative times, the middle of the wavelet is time zero.
    """
    time = time_ms - (time_ms[0] + time_ms[-1]) / 2 if time_ms[0] >= 0 else time_ms
    count = int(max(abs(time[0]), abs(time[-1])) // step_ms)
    grid = np.arange(-count, count + 1) * step_ms
    return np.asarray(np.interp(grid, time, amplitude, left=0.0, right=0.0), dtype=np.float64)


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


def check_segy_header(path: Path) -> None:
    """Refuses what is clearly not a SEG-Y file, before the library opens it."""
    with path.open("rb") as handle:
        head = handle.read(SEGY_HEADER_BYTES)
    if len(head) < SEGY_HEADER_BYTES:
        raise InvalidInputError(
            "This is not a SEG-Y file: it is shorter than its 3600-byte header."
        )
    samples = int.from_bytes(head[3220:3222], "big")
    code = int.from_bytes(head[3224:3226], "big")
    extended = int.from_bytes(head[3504:3506], "big")
    if samples == 0 or code not in SEGY_BYTES_PER_SAMPLE:
        raise InvalidInputError("This is not a SEG-Y file: its binary header is not valid.")
    trace_bytes = SEGY_TRACE_HEADER_BYTES + samples * SEGY_BYTES_PER_SAMPLE[code]
    if extended == 0 and (path.stat().st_size - SEGY_HEADER_BYTES) % trace_bytes:
        raise InvalidInputError(
            "The SEG-Y file is cut short, or its traces do not all have the length "
            "its header declares."
        )


def index_segy(path: Path) -> SegyIndex:
    """X and Y of every trace, from the trace headers, scaled by the coordinate scalar."""
    check_segy_header(path)
    try:
        with segyio.open(str(path), "r", ignore_geometry=True) as segy:
            if len(segy.samples) < 2:
                raise InvalidInputError("The SEG-Y file has fewer than 2 samples per trace.")
            scalar = np.asarray(segy.attributes(segyio.TraceField.SourceGroupScalar)[:], float)
            for x_field, y_field in SEGY_COORDINATES:
                raw_x = np.asarray(segy.attributes(x_field)[:], dtype=np.float64)
                raw_y = np.asarray(segy.attributes(y_field)[:], dtype=np.float64)
                if np.any(raw_x) or np.any(raw_y):
                    break
            else:
                raise InvalidInputError(
                    "The SEG-Y trace headers have no X/Y coordinates "
                    "(CDP_X/CDP_Y or SourceX/SourceY)."
                )
    except (RuntimeError, OSError, ValueError) as error:
        raise InvalidInputError(f"This is not a readable SEG-Y file: {error}") from None
    factor = np.where(scalar > 0, scalar, np.where(scalar < 0, 1 / np.abs(scalar), 1.0))
    return SegyIndex(x=raw_x * factor, y=raw_y * factor)


def nearest_trace(index: SegyIndex, x: float, y: float) -> int:
    """The trace closest to a point, unless the point is clearly outside the volume."""
    tree = cKDTree(np.column_stack([index.x, index.y]))
    distance, trace = tree.query([x, y])
    if len(index.x) > 1:
        step = max(len(index.x) // SPACING_SAMPLE, 1)
        neighbours = tree.query(np.column_stack([index.x[::step], index.y[::step]]), k=2)[0][:, 1]
        spacing = float(np.median(neighbours[neighbours > 0])) if np.any(neighbours > 0) else 1.0
        if distance > SPACING_TOLERANCE * spacing:
            raise InvalidInputError(
                f"The well is outside the seismic volume "
                f"(the nearest trace is {distance:.0f} m away)."
            )
    return int(trace)


def read_trace(path: Path, trace_index: int) -> tuple[Array, Array]:
    with segyio.open(str(path), "r", ignore_geometry=True) as segy:
        trace = np.asarray(segy.trace[trace_index], dtype=np.float64)
        time = np.asarray(segy.samples, dtype=np.float64)
    return trace, time


def write_trace_segy(path: Path, trace: Array, time_ms: Array, x: float, y: float) -> None:
    spec = segyio.spec()
    spec.format = 5
    spec.samples = time_ms
    spec.tracecount = 1
    with segyio.create(str(path), spec) as segy:
        segy.bin[segyio.BinField.Interval] = int(round((time_ms[1] - time_ms[0]) * 1000))
        segy.header[0] = {
            segyio.TraceField.SourceGroupScalar: -100,
            segyio.TraceField.CDP_X: int(round(x * 100)),
            segyio.TraceField.CDP_Y: int(round(y * 100)),
            segyio.TraceField.TRACE_SAMPLE_COUNT: len(time_ms),
        }
        segy.trace[0] = trace.astype(np.float32)


def write_las_text(las: lasio.LASFile) -> str:
    buffer = io.StringIO()
    las.write(buffer, version=2.0)
    return buffer.getvalue()

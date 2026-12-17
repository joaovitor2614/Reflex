"""Files produced by a finished tie."""

import tempfile
from pathlib import Path

import lasio
import numpy as np

from app.core.exceptions import NotFoundError
from app.well_tie import io, tdr
from app.well_tie.config import Evaluation, TieInputs

CHECKSHOT_EVERY = 40  # samples, 20 m at the synthetic sampling

FILES = ("checkshot_tied.txt", "logs_tied.las", "seismic_trace.csv", "seismic_trace.sgy")


def _checkshot(well_id: str, inputs: TieInputs, evaluation: Evaluation) -> str:
    picks = np.unique(np.append(np.arange(0, len(inputs.md_m), CHECKSHOT_EVERY), -1))
    picks = np.unique(picks % len(inputs.md_m))
    return io.format_checkshot(well_id, inputs.md_m[picks], evaluation.twt_ms[picks])


def _logs(well_id: str, inputs: TieInputs, evaluation: Evaluation) -> str:
    las = lasio.LASFile()
    las.well["WELL"] = lasio.HeaderItem("WELL", value=well_id)
    las.append_curve("DEPT", inputs.md_m, unit="M", descr="Measured depth")
    las.append_curve("DT", inputs.dt_us_m, unit="US/M", descr="Sonic used in the tie")
    las.append_curve("RHOB", inputs.rhob, unit="G/C3", descr="Density used in the tie")
    las.append_curve(
        "DT_TIED",
        tdr.sonic_from_tdr(inputs.md_m, evaluation.twt_ms),
        unit="US/M",
        descr="Sonic consistent with the tied TDR",
    )
    las.append_curve("AI", inputs.rhob * 1e6 / inputs.dt_us_m, unit="M/S.G/C3", descr="Impedance")
    las.append_curve("TWT", evaluation.twt_ms, unit="MS", descr="Tied two-way time")
    return io.write_las_text(las)


def _trace_csv(inputs: TieInputs, evaluation: Evaluation) -> str:
    rows = ["twt_ms,seismic,synthetic"]
    rows += [
        f"{t:.0f},{s:.7g},{y:.7g}"
        for t, s, y in zip(inputs.time_ms, inputs.seismic, evaluation.synthetic, strict=True)
    ]
    return "\n".join(rows) + "\n"


def export_file(
    name: str,
    well_id: str,
    position: tuple[float, float],
    inputs: TieInputs,
    evaluation: Evaluation,
) -> bytes:
    if name == "checkshot_tied.txt":
        return _checkshot(well_id, inputs, evaluation).encode()
    if name == "logs_tied.las":
        return _logs(well_id, inputs, evaluation).encode()
    if name == "seismic_trace.csv":
        return _trace_csv(inputs, evaluation).encode()
    if name == "seismic_trace.sgy":
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / name
            io.write_trace_segy(path, inputs.seismic, inputs.time_ms, *position)
            return path.read_bytes()
    raise NotFoundError(f"There is no export named {name!r}.")

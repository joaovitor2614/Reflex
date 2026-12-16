"""File-based access to wells, checkshots and seismic under the data directory."""

import re
from pathlib import Path

import lasio

from app.core.exceptions import InvalidInputError, NotFoundError
from app.well_tie import io, tdr, wavelets
from app.well_tie.config import Array, Checkshot, TieInputs

MAX_CHECKSHOT_BYTES = 100_000


class DatasetRepository:
    def __init__(self, root: Path) -> None:
        self.root = root

    def well_ids(self) -> list[str]:
        folder = self.root / "wells"
        return sorted(p.name for p in folder.iterdir() if p.is_dir()) if folder.is_dir() else []

    def _well_dir(self, well_id: str) -> Path:
        # Only listed names are accepted, so ids can never escape the data directory.
        if well_id not in self.well_ids():
            raise NotFoundError(f"Well {well_id!r} does not exist.")
        return self.root / "wells" / well_id

    def logs(self, well_id: str) -> lasio.LASFile:
        return io.read_las(self._well_dir(well_id) / "logs.las")

    def position(self, las: lasio.LASFile) -> tuple[int, int]:
        return int(las.well["ILINE"].value), int(las.well["XLINE"].value)

    def checkshot_ids(self, well_id: str) -> list[str]:
        return sorted(p.stem for p in (self._well_dir(well_id) / "checkshots").glob("*.txt"))

    def _md_range(self, las: lasio.LASFile) -> tuple[float, float]:
        return float(las.index[0]), float(las.index[-1])

    def checkshot(self, well_id: str, checkshot_id: str) -> Checkshot:
        if checkshot_id not in self.checkshot_ids(well_id):
            raise NotFoundError(f"Checkshot {checkshot_id!r} does not exist.")
        path = self._well_dir(well_id) / "checkshots" / f"{checkshot_id}.txt"
        return io.parse_checkshot(path.read_text("utf-8"), self._md_range(self.logs(well_id)))

    def save_checkshot(self, well_id: str, filename: str, content: bytes) -> str:
        if not filename.lower().endswith(".txt"):
            raise InvalidInputError("The checkshot must be a .txt file.")
        if len(content) > MAX_CHECKSHOT_BYTES:
            raise InvalidInputError("The checkshot file is larger than 100 KB.")
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise InvalidInputError("The checkshot file is not UTF-8 text.") from None
        io.parse_checkshot(text, self._md_range(self.logs(well_id)))
        stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(filename).stem)[:60] or "checkshot"
        name, counter = stem, 2
        while name in self.checkshot_ids(well_id):
            name, counter = f"{stem}_{counter}", counter + 1
        (self._well_dir(well_id) / "checkshots" / f"{name}.txt").write_text(text, "utf-8")
        return name

    def trace(self, iline: int, xline: int) -> tuple[Array, Array]:
        return io.read_trace(self.root / "seismic.segy", iline, xline)

    def tie_inputs(
        self, well_id: str, dt_curve: str, rhob_curve: str, checkshot_id: str, wavelet_id: str
    ) -> TieInputs:
        las = self.logs(well_id)
        for name in (dt_curve, rhob_curve):
            if name not in las.curves.keys():
                raise NotFoundError(f"Curve {name!r} does not exist in {well_id}.")
        if wavelet_id not in {spec.id for spec in wavelets.SPECS}:
            raise NotFoundError(f"Wavelet {wavelet_id!r} does not exist.")
        md = las.index.astype(float)
        dt = io.curve_si(las, dt_curve)
        seismic, time = self.trace(*self.position(las))
        return TieInputs(
            md_m=md,
            dt_us_m=dt,
            rhob=io.curve_si(las, rhob_curve),
            initial_twt_ms=tdr.initial_tdr(md, dt, self.checkshot(well_id, checkshot_id)),
            seismic=seismic,
            time_ms=time,
            wavelet=wavelets.make_wavelet(wavelet_id),
        )

"""File-based access to wells, checkshots, seismic volumes and wavelets under the data directory.

Layout: wells/<id>/{logs.las, well.json, checkshots/*.txt}, seismic/<id>.segy with its
<id>.index.npz, and wavelets/<id>.txt for imported wavelets.
"""

import asyncio
import json
import re
import uuid
from collections.abc import AsyncIterator
from pathlib import Path

import lasio
import numpy as np

from app.core.exceptions import InvalidInputError, NotFoundError, PayloadTooLargeError
from app.well_tie import io, tdr, wavelets
from app.well_tie.config import (
    DEFAULT_TEXT_FORMAT,
    Array,
    Checkshot,
    SegyIndex,
    TextFormat,
    TieInputs,
)

MAX_LAS_BYTES = 100 * 1024**2
MAX_CHECKSHOT_BYTES = 5_000_000
MAX_WAVELET_BYTES = 1_000_000
MAX_SEISMIC_BYTES = 2 * 1024**3
SEGY_SUFFIXES = (".sgy", ".segy")


def _stem(name: str, fallback: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", Path(name).stem)[:60].strip("_") or fallback


def _unique(stem: str, taken: set[str]) -> str:
    name, counter = stem, 2
    while name in taken:
        name, counter = f"{stem}_{counter}", counter + 1
    return name


def _text(content: bytes, what: str, limit: int) -> str:
    if len(content) > limit:
        raise PayloadTooLargeError(f"The {what} file is larger than {limit / 1024**2:g} MB.")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("latin-1")  # LAS and TDR files are often Latin-1


class DatasetRepository:
    def __init__(self, root: Path) -> None:
        self.root = root

    # ---- wells ----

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

    def position(self, well_id: str) -> tuple[float, float]:
        """X and Y of the well: the ones given at import, or those in the LAS header."""
        saved = self._well_dir(well_id) / "well.json"
        if saved.exists():
            data = json.loads(saved.read_text("utf-8"))
            return float(data["x"]), float(data["y"])
        position = io.well_position(self.logs(well_id))
        if position is None:
            raise InvalidInputError(f"Well {well_id!r} has no X/Y coordinates.")
        return position

    def save_well(
        self, filename: str, content: bytes, x: float | None = None, y: float | None = None
    ) -> str:
        if not filename.lower().endswith(".las"):
            raise InvalidInputError("The well must be a .las file.")
        text = _text(content, "LAS", MAX_LAS_BYTES)
        las = io.parse_well_las(text)
        position = io.well_position(las)
        if position is None:
            if x is None or y is None:
                raise InvalidInputError(
                    "The LAS file has no X/Y coordinates. Enter X and Y to link the well "
                    "to the seismic."
                )
            position = (x, y)
        label = str(las.well["WELL"].value) if "WELL" in las.well else ""
        well_id = _unique(_stem(label, _stem(filename, "well")), set(self.well_ids()))
        folder = self.root / "wells" / well_id
        (folder / "checkshots").mkdir(parents=True)
        (folder / "logs.las").write_text(text, "utf-8")
        (folder / "well.json").write_text(json.dumps({"x": position[0], "y": position[1]}), "utf-8")
        return well_id

    # ---- checkshots ----

    def checkshot_ids(self, well_id: str) -> list[str]:
        return sorted(p.stem for p in (self._well_dir(well_id) / "checkshots").glob("*.txt"))

    def _md_range(self, las: lasio.LASFile) -> tuple[float, float]:
        return float(las.index[0]), float(las.index[-1])

    def checkshot(self, well_id: str, checkshot_id: str) -> Checkshot:
        if checkshot_id not in self.checkshot_ids(well_id):
            raise NotFoundError(f"Checkshot {checkshot_id!r} does not exist.")
        path = self._well_dir(well_id) / "checkshots" / f"{checkshot_id}.txt"
        return io.parse_checkshot(path.read_text("utf-8"), self._md_range(self.logs(well_id)))

    def save_checkshot(
        self,
        well_id: str,
        filename: str,
        content: bytes,
        *,
        owt: bool = False,
        tvdss: bool = False,
        text_format: TextFormat = DEFAULT_TEXT_FORMAT,
    ) -> str:
        if not filename.lower().endswith((".txt", ".las")):
            raise InvalidInputError("The checkshot must be a .txt or .las file.")
        text = _text(content, "checkshot", MAX_CHECKSHOT_BYTES)
        las = self.logs(well_id)
        kb = 0.0
        if tvdss:
            found = io.kb_elevation(las)
            if found is None:
                raise InvalidInputError(
                    "The well has no KB elevation (EKB or KB) to convert TVDSS to MD."
                )
            kb = found
        shots = io.parse_checkshot(
            text, self._md_range(las), owt=owt, kb_m=kb, text_format=text_format
        )
        name = _unique(_stem(filename, "checkshot"), set(self.checkshot_ids(well_id)))
        (self._well_dir(well_id) / "checkshots" / f"{name}.txt").write_text(
            io.format_checkshot(well_id, shots.md_m, shots.twt_ms), "utf-8"
        )
        return name

    # ---- seismic ----

    def seismic_ids(self) -> list[str]:
        folder = self.root / "seismic"
        return sorted(p.stem for p in folder.glob("*.segy")) if folder.is_dir() else []

    def _seismic_path(self, seismic_id: str) -> Path:
        if seismic_id not in self.seismic_ids():
            raise NotFoundError(f"Seismic volume {seismic_id!r} does not exist.")
        return self.root / "seismic" / f"{seismic_id}.segy"

    def _index(self, path: Path) -> SegyIndex:
        stored = path.with_suffix(".index.npz")
        if not stored.exists():
            index = io.index_segy(path)
            np.savez(stored, x=index.x, y=index.y)
            return index
        with np.load(stored) as data:
            return SegyIndex(x=data["x"], y=data["y"])

    async def save_seismic(self, filename: str, chunks: AsyncIterator[bytes]) -> str:
        """Streams a SEG-Y volume to disk, refusing it past the size limit."""
        if not filename.lower().endswith(SEGY_SUFFIXES):
            raise InvalidInputError("The seismic volume must be a .sgy or .segy file.")
        folder = self.root / "seismic"
        folder.mkdir(parents=True, exist_ok=True)
        partial = folder / f".{uuid.uuid4().hex}.partial"
        size = 0
        try:
            with partial.open("wb") as handle:
                async for chunk in chunks:
                    size += len(chunk)
                    if size > MAX_SEISMIC_BYTES:
                        raise PayloadTooLargeError("The seismic volume is larger than 2 GB.")
                    await asyncio.to_thread(handle.write, chunk)
            name = _unique(_stem(filename, "seismic"), set(self.seismic_ids()))
            final = folder / f"{name}.segy"
            partial.rename(final)
        finally:
            partial.unlink(missing_ok=True)
        try:
            await asyncio.to_thread(self._index, final)
        except InvalidInputError:
            final.unlink(missing_ok=True)
            final.with_suffix(".index.npz").unlink(missing_ok=True)
            raise
        return name

    def trace(self, seismic_id: str, x: float, y: float) -> tuple[Array, Array]:
        path = self._seismic_path(seismic_id)
        return io.read_trace(path, io.nearest_trace(self._index(path), x, y))

    # ---- wavelets ----

    def _imported_wavelets(self) -> list[Path]:
        folder = self.root / "wavelets"
        return sorted(folder.glob("*.txt")) if folder.is_dir() else []

    def wavelet_names(self) -> list[tuple[str, str]]:
        """(id, display name), the built-in wavelets first."""
        imported = [(p.stem, p.stem) for p in self._imported_wavelets()]
        return [(spec.id, spec.name) for spec in wavelets.SPECS] + imported

    def save_wavelet(
        self, filename: str, content: bytes, text_format: TextFormat = DEFAULT_TEXT_FORMAT
    ) -> str:
        if not filename.lower().endswith(".txt"):
            raise InvalidInputError("The wavelet must be a .txt file.")
        text = _text(content, "wavelet", MAX_WAVELET_BYTES)
        time_ms, amplitude = io.parse_wavelet(text, text_format)
        taken = {wavelet_id for wavelet_id, _ in self.wavelet_names()}
        name = _unique(_stem(filename, "wavelet"), taken)
        (self.root / "wavelets").mkdir(parents=True, exist_ok=True)
        (self.root / "wavelets" / f"{name}.txt").write_text(
            io.format_wavelet(time_ms, amplitude), "utf-8"
        )
        return name

    def wavelet(self, wavelet_id: str) -> tuple[Array, Array]:
        """Time in ms and amplitude, as defined or stored."""
        if wavelet_id in {spec.id for spec in wavelets.SPECS}:
            samples = wavelets.make_wavelet(wavelet_id)
            half = len(samples) // 2
            time = np.asarray(
                (np.arange(len(samples)) - half) * wavelets.SAMPLE_MS, dtype=np.float64
            )
            return time, samples
        path = self.root / "wavelets" / f"{wavelet_id}.txt"
        if wavelet_id not in {p.stem for p in self._imported_wavelets()}:
            raise NotFoundError(f"Wavelet {wavelet_id!r} does not exist.")
        return io.parse_wavelet(path.read_text("utf-8"))

    def _wavelet_for(self, wavelet_id: str, step_ms: float) -> Array:
        if wavelet_id in {spec.id for spec in wavelets.SPECS}:
            return wavelets.make_wavelet(wavelet_id, step_ms)
        return io.resample_wavelet(*self.wavelet(wavelet_id), step_ms)

    # ---- a tie ----

    def tie_inputs(
        self,
        well_id: str,
        dt_curve: str,
        rhob_curve: str,
        checkshot_id: str,
        wavelet_id: str,
        seismic_id: str,
    ) -> TieInputs:
        las = self.logs(well_id)
        for name in (dt_curve, rhob_curve):
            if name not in las.curves.keys():
                raise NotFoundError(f"Curve {name!r} does not exist in {well_id}.")
        md = las.index.astype(float)
        dt = io.curve_si(las, dt_curve)
        seismic, time = self.trace(seismic_id, *self.position(well_id))
        return TieInputs(
            md_m=md,
            dt_us_m=dt,
            rhob=io.curve_si(las, rhob_curve),
            initial_twt_ms=tdr.initial_tdr(md, dt, self.checkshot(well_id, checkshot_id)),
            seismic=seismic,
            time_ms=time,
            wavelet=self._wavelet_for(wavelet_id, float(time[1] - time[0])),
        )

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request, UploadFile

from app.agent.llm import available_model
from app.core.exceptions import ConflictError, PayloadTooLargeError
from app.repositories.datasets import (
    MAX_CHECKSHOT_BYTES,
    MAX_LAS_BYTES,
    MAX_SEISMIC_BYTES,
    MAX_WAVELET_BYTES,
    DatasetRepository,
)
from app.routers.deps import get_repository
from app.schemas.datasets import (
    Created,
    LlmStatus,
    SeismicSummary,
    Wavelet,
    WellDetail,
    WellSummary,
)
from app.settings.config import Settings
from app.settings.loader import get_settings
from app.well_tie import io
from app.well_tie.config import Delimiter, TextFormat

router = APIRouter(tags=["datasets"])

MAX_SKIP_LINES = 10_000

Repository = Annotated[DatasetRepository, Depends(get_repository)]


@router.get("/wells")
def list_wells(repository: Repository) -> list[WellSummary]:
    return [WellSummary(id=i) for i in repository.well_ids()]


@router.get("/wells/{well_id}")
def get_well(well_id: str, repository: Repository) -> WellDetail:
    las = repository.logs(well_id)
    return WellDetail(
        id=well_id,
        dt_curves=io.dt_curves(las),
        rhob_curves=io.rhob_curves(las),
        checkshots=repository.checkshot_ids(well_id),
    )


@router.post("/wells", status_code=201)
def import_well(
    file: UploadFile,
    repository: Repository,
    x: Annotated[float | None, Form()] = None,
    y: Annotated[float | None, Form()] = None,
) -> Created:
    content = file.file.read(MAX_LAS_BYTES + 1)
    return Created(id=repository.save_well(file.filename or "", content, x, y))


@router.post("/wells/{well_id}/checkshots", status_code=201)
def upload_checkshot(
    well_id: str,
    file: UploadFile,
    repository: Repository,
    owt: Annotated[bool, Form()] = False,
    tvdss: Annotated[bool, Form()] = False,
    delimiter: Annotated[Delimiter, Form()] = "auto",
    skip_lines: Annotated[int, Form(ge=0, le=MAX_SKIP_LINES)] = 0,
) -> Created:
    content = file.file.read(MAX_CHECKSHOT_BYTES + 1)
    name = repository.save_checkshot(
        well_id,
        file.filename or "",
        content,
        owt=owt,
        tvdss=tvdss,
        text_format=TextFormat(delimiter, skip_lines),
    )
    return Created(id=name)


@router.get("/seismic")
def list_seismic(repository: Repository) -> list[SeismicSummary]:
    return [SeismicSummary(id=i) for i in repository.seismic_ids()]


@router.put("/seismic/{filename}", status_code=201)
async def import_seismic(filename: str, request: Request, repository: Repository) -> Created:
    """The raw file as the request body, so it streams to disk and progress can be shown."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_SEISMIC_BYTES:
        raise PayloadTooLargeError("The seismic volume is larger than 2 GB.")
    return Created(id=await repository.save_seismic(filename, request.stream()))


@router.get("/wavelets")
def list_wavelets(repository: Repository) -> list[Wavelet]:
    result = []
    for wavelet_id, name in repository.wavelet_names():
        time_ms, samples = repository.wavelet(wavelet_id)
        result.append(
            Wavelet(
                id=wavelet_id,
                name=name,
                time_ms=[round(float(t), 3) for t in time_ms],
                samples=[round(float(v), 4) for v in samples],
            )
        )
    return result


@router.post("/wavelets", status_code=201)
def import_wavelet(
    file: UploadFile,
    repository: Repository,
    delimiter: Annotated[Delimiter, Form()] = "auto",
    skip_lines: Annotated[int, Form(ge=0, le=MAX_SKIP_LINES)] = 0,
) -> Created:
    content = file.file.read(MAX_WAVELET_BYTES + 1)
    saved = repository.save_wavelet(file.filename or "", content, TextFormat(delimiter, skip_lines))
    return Created(id=saved)


@router.get("/llm/status")
def llm_status(settings: Settings = Depends(get_settings)) -> LlmStatus:
    try:
        name = available_model(settings)
    except ConflictError as error:
        return LlmStatus(ready=False, model=None, message=str(error))
    return LlmStatus(ready=True, model=name, message="Model ready.")

from fastapi import APIRouter, Depends, UploadFile

from app.agent.llm import available_model
from app.core.exceptions import ConflictError
from app.repositories.datasets import MAX_CHECKSHOT_BYTES, DatasetRepository
from app.routers.deps import get_repository
from app.schemas.datasets import CheckshotCreated, LlmStatus, Wavelet, WellDetail, WellSummary
from app.settings.config import Settings
from app.settings.loader import get_settings
from app.well_tie import wavelets

router = APIRouter(tags=["datasets"])


@router.get("/wells")
def list_wells(repository: DatasetRepository = Depends(get_repository)) -> list[WellSummary]:
    return [WellSummary(id=i) for i in repository.well_ids()]


@router.get("/wells/{well_id}")
def get_well(well_id: str, repository: DatasetRepository = Depends(get_repository)) -> WellDetail:
    las = repository.logs(well_id)
    units = {curve.mnemonic: str(curve.unit).upper() for curve in las.curves}
    return WellDetail(
        id=well_id,
        dt_curves=[n for n, u in units.items() if u in ("US/M", "US/F", "US/FT")],
        rhob_curves=[n for n, u in units.items() if u in ("G/C3", "G/CM3", "K/M3")],
        checkshots=repository.checkshot_ids(well_id),
    )


@router.post("/wells/{well_id}/checkshots", status_code=201)
def upload_checkshot(
    well_id: str, file: UploadFile, repository: DatasetRepository = Depends(get_repository)
) -> CheckshotCreated:
    content = file.file.read(MAX_CHECKSHOT_BYTES + 1)
    return CheckshotCreated(id=repository.save_checkshot(well_id, file.filename or "", content))


@router.get("/wavelets")
def list_wavelets() -> list[Wavelet]:
    result = []
    for spec in wavelets.SPECS:
        samples = wavelets.make_wavelet(spec.id)
        half = len(samples) // 2
        result.append(
            Wavelet(
                id=spec.id,
                name=spec.name,
                time_ms=[(i - half) * wavelets.SAMPLE_MS for i in range(len(samples))],
                samples=[round(float(v), 4) for v in samples],
            )
        )
    return result


@router.get("/llm/status")
def llm_status(settings: Settings = Depends(get_settings)) -> LlmStatus:
    try:
        name = available_model(settings)
    except ConflictError as error:
        return LlmStatus(ready=False, model=None, message=str(error))
    return LlmStatus(ready=True, model=name, message="Model ready.")

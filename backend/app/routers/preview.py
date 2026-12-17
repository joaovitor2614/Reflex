from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.repositories.datasets import DatasetRepository
from app.routers.deps import get_repository
from app.schemas.runs import RunRequest
from app.services.preview import preview

router = APIRouter(tags=["preview"])


@router.get("/preview")
def get_preview(
    request: Annotated[RunRequest, Query()],
    repository: DatasetRepository = Depends(get_repository),
) -> dict[str, Any]:  # Any: JSON
    return preview(request, repository)

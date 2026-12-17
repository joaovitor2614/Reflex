"""The tie before any adjustment, for the browser to show as soon as a selection is complete."""

from typing import Any

from app.agent.view import build_view
from app.repositories.datasets import DatasetRepository
from app.schemas.runs import RunRequest
from app.well_tie import model
from app.well_tie.config import TieState


def preview(request: RunRequest, repository: DatasetRepository) -> dict[str, Any]:  # Any: JSON
    inputs = repository.tie_inputs(
        request.well_id,
        request.dt_curve,
        request.rhob_curve,
        request.checkshot_id,
        request.wavelet_id,
        request.seismic_id,
    )
    return build_view(inputs, model.evaluate(inputs, TieState()))

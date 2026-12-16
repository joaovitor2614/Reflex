from collections.abc import Callable

from fastapi import Depends, Request

from app.agent.config import Chat
from app.agent.llm import make_chat_model
from app.repositories.datasets import DatasetRepository
from app.services.runs import RunService
from app.settings.config import Settings
from app.settings.loader import get_settings


def get_repository(settings: Settings = Depends(get_settings)) -> DatasetRepository:
    return DatasetRepository(settings.data_dir)


def get_runs(request: Request) -> RunService:
    service: RunService = request.app.state.runs
    return service


def get_chat_factory(settings: Settings = Depends(get_settings)) -> Callable[[], Chat]:
    return lambda: make_chat_model(settings)

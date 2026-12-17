from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import ReflexError
from app.routers import datasets, health, preview, runs
from app.services.runs import RunService
from app.settings.loader import get_settings


async def reflex_error_handler(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, ReflexError)
    return JSONResponse({"detail": str(error)}, status_code=error.status_code)


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title=settings.app_name)
    application.state.runs = RunService()
    application.add_exception_handler(ReflexError, reflex_error_handler)
    application.include_router(health.router)
    application.include_router(datasets.router)
    application.include_router(preview.router)
    application.include_router(runs.router)
    return application


app = create_app()

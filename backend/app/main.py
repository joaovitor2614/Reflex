from fastapi import FastAPI

from app.routers import health
from app.settings.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(title=settings.app_name)
    application.include_router(health.router)
    return application


app = create_app()

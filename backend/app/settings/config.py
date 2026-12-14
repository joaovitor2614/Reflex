import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str
    cors_origins: list[str]


def get_settings() -> Settings:
    origins = os.getenv("CORS_ORIGINS", "")
    return Settings(
        app_name=os.getenv("APP_NAME", "Reflex"),
        cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
    )

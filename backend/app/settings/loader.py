"""Reads the settings from the environment."""

import os
from pathlib import Path

from dotenv import load_dotenv

from app.settings.config import Settings

load_dotenv()

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def get_settings() -> Settings:
    origins = os.getenv("CORS_ORIGINS", "")
    return Settings(
        app_name=os.getenv("APP_NAME", "Reflex"),
        cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        data_dir=Path(os.getenv("DATA_DIR") or BACKEND_ROOT / "data"),
        llm_base_url=os.getenv("LLM_BASE_URL") or "http://localhost:1234/v1",
        llm_model=os.getenv("LLM_MODEL", ""),
        llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S") or 120),
    )

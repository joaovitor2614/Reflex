import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    app_name: str
    cors_origins: list[str]
    data_dir: Path
    llm_base_url: str
    llm_model: str
    llm_timeout_s: float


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

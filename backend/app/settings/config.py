"""Types of the application settings."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str
    cors_origins: list[str]
    data_dir: Path
    llm_base_url: str
    llm_model: str
    llm_timeout_s: float

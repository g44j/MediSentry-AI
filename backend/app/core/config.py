"""Application settings, read from environment variables prefixed MEDISENTRY_."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

# backend/app/core/config.py -> parents[2] is the backend folder
BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "medisentry.db"


class Settings(BaseSettings):
    """Runtime settings. Every field can be overridden with MEDISENTRY_<NAME>."""

    model_config = SettingsConfigDict(
        env_prefix="MEDISENTRY_",
        env_file=BACKEND_DIR / ".env",
        extra="ignore",
    )

    database_url: str | None = None
    seed: int = 42
    echo_sql: bool = False

    @property
    def sqlalchemy_url(self) -> str | URL:
        """Return the configured URL, or the default SQLite file in backend/data."""
        if self.database_url:
            return self.database_url
        return URL.create("sqlite", database=str(DEFAULT_DB_PATH))


@lru_cache
def get_settings() -> Settings:
    return Settings()

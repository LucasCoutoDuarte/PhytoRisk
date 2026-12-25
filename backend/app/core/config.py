"""Application settings, loaded from environment variables or a local `.env`."""

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_name: str = "PhytoRisk API"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./data/phytorisk.db"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    # Open-Meteo (public, no API key)
    open_meteo_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    past_days: int = Field(default=7, ge=1, le=92)
    # Open-Meteo counts today as the first forecast day: 7 + 7 gives a 14-day window.
    forecast_days: int = Field(default=7, ge=3, le=16)
    http_timeout_seconds: float = Field(default=10.0, gt=0)
    http_max_attempts: int = Field(default=3, ge=1)
    http_backoff_seconds: float = Field(default=0.5, ge=0)

    # Snapshots younger than this are served from SQLite without calling Open-Meteo.
    cache_ttl_minutes: int = Field(default=30, ge=0)

    etl_scheduler_enabled: bool = True
    etl_interval_minutes: int = Field(default=60, ge=1)
    # The scheduled job refreshes the presets plus the most recently viewed locations.
    etl_max_tracked_locations: int = Field(default=20, ge=3)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

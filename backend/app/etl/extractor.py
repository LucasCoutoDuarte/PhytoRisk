"""Extract: asynchronous ingestion from the public Open-Meteo APIs."""

import asyncio
import logging
import random
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

HOURLY_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "precipitation",
    "wind_speed_10m",
    "et0_fao_evapotranspiration",
    "vapour_pressure_deficit",
)
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ExtractionError(RuntimeError):
    """Open-Meteo could not be reached or returned an unusable payload."""


async def _get_json(url: str, params: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """GET with timeout, retrying transient failures with exponential backoff and jitter."""
    error = "no attempt made"
    async with httpx.AsyncClient(timeout=settings.http_timeout_seconds) as client:
        for attempt in range(1, settings.http_max_attempts + 1):
            try:
                response = await client.get(url, params=params)
                if response.is_success:
                    payload = response.json()
                    if not isinstance(payload, dict):
                        raise ExtractionError("Open-Meteo returned an unexpected JSON type")
                    return payload
                error = f"HTTP {response.status_code}"
                if response.status_code not in RETRYABLE_STATUS:
                    raise ExtractionError(f"Open-Meteo rejected the request: {error}")
            except httpx.TransportError as exc:
                error = type(exc).__name__
            except ValueError as exc:
                raise ExtractionError("Open-Meteo returned invalid JSON") from exc

            logger.warning("Open-Meteo attempt %d failed: %s", attempt, error)
            if attempt < settings.http_max_attempts:
                delay = settings.http_backoff_seconds * 2 ** (attempt - 1)
                await asyncio.sleep(delay * random.uniform(0.8, 1.2))
    raise ExtractionError(
        f"Open-Meteo unavailable after {settings.http_max_attempts} attempts: {error}"
    )


def _validate_forecast(payload: dict[str, Any]) -> None:
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict) or not hourly.get("time"):
        raise ExtractionError("Forecast payload has no hourly series")
    expected = len(hourly["time"])
    for name in HOURLY_VARIABLES:
        values = hourly.get(name)
        if not isinstance(values, list) or len(values) != expected:
            raise ExtractionError(f"Forecast variable '{name}' is missing or truncated")


async def fetch_forecast(
    latitude: float, longitude: float, settings: Settings | None = None
) -> dict[str, Any]:
    settings = settings or get_settings()
    payload = await _get_json(
        settings.open_meteo_forecast_url,
        {
            "latitude": latitude,
            "longitude": longitude,
            "hourly": ",".join(HOURLY_VARIABLES),
            "past_days": settings.past_days,
            "forecast_days": settings.forecast_days,
            "wind_speed_unit": "kmh",
            "timezone": "auto",
        },
        settings,
    )
    _validate_forecast(payload)
    return payload


async def search_places(
    query: str, language: str = "pt", limit: int = 6, settings: Settings | None = None
) -> list[dict[str, Any]]:
    settings = settings or get_settings()
    payload = await _get_json(
        settings.open_meteo_geocoding_url,
        {"name": query, "count": limit, "language": language, "format": "json"},
        settings,
    )
    return payload.get("results") or []

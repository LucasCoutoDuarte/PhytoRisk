"""Test settings must be in place before any `app` module is imported."""

import os
import tempfile
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

_DB_DIR = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ.update(
    DATABASE_URL=f"sqlite:///{Path(_DB_DIR.name, 'test.db').as_posix()}",
    ETL_SCHEDULER_ENABLED="false",
    HTTP_BACKOFF_SECONDS="0",
    HTTP_MAX_ATTEMPTS="3",
    CACHE_TTL_MINUTES="30",
    PAST_DAYS="7",
    FORECAST_DAYS="7",
)

import httpx  # noqa: E402
import pytest  # noqa: E402
import respx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

UTC_OFFSET = -4 * 3600
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


def make_payload(days: int = 14, past_days: int = 7, **overrides) -> dict:
    """Open-Meteo-shaped payload: warm days, and wet 20-22 deg C nights from 19h to 06h."""
    local_now = datetime.now(UTC).replace(tzinfo=None) + timedelta(seconds=UTC_OFFSET)
    start = local_now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=past_days)
    times = [start + timedelta(hours=hour) for hour in range(days * 24)]
    night = [time.hour >= 19 or time.hour < 7 for time in times]
    hourly = {
        "time": [time.strftime("%Y-%m-%dT%H:%M") for time in times],
        "temperature_2m": [21.0 if wet else 29.0 for wet in night],
        "relative_humidity_2m": [95 if wet else 60 for wet in night],
        "dew_point_2m": [20.2 if wet else 20.4 for wet in night],
        "precipitation": [0.0] * len(times),
        "wind_speed_10m": [6.0] * len(times),
        "et0_fao_evapotranspiration": [0.0 if wet else 0.4 for wet in night],
        "vapour_pressure_deficit": [0.1 if wet else 1.6 for wet in night],
    }
    hourly.update(overrides)
    return {
        "latitude": -12.5,
        "longitude": -55.7,
        "timezone": "America/Cuiaba",
        "utc_offset_seconds": UTC_OFFSET,
        "hourly": hourly,
    }


@pytest.fixture
def payload() -> dict:
    return make_payload()


@pytest.fixture(autouse=True)
def clean_database() -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def session():
    with SessionLocal() as db:
        yield db


@pytest.fixture
def open_meteo() -> Iterator[respx.MockRouter]:
    """Blocks real network access: unmocked requests fail the test."""
    with respx.mock(assert_all_called=False) as router:
        yield router


@pytest.fixture
def mock_forecast(open_meteo, payload) -> respx.Route:
    return open_meteo.get(FORECAST_URL).mock(return_value=httpx.Response(200, json=payload))


@pytest.fixture
def client(open_meteo) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def expire_cache(session) -> Callable[[], None]:
    """Age every ETL run past the cache TTL."""

    def _expire() -> None:
        from app.core.database import EtlRun

        for run in session.query(EtlRun):
            run.finished_at -= timedelta(hours=2)
        session.commit()

    return _expire

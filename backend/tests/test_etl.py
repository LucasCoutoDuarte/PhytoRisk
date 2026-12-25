import asyncio

import httpx
import pandas as pd
import pytest
from sqlalchemy import func, select

from app.core.database import DailyRecord, EtlRun, HourlyRecord, Location
from app.etl import extractor, loader, pipeline, scheduler
from app.etl.transformer import TransformError, transform
from tests.conftest import FORECAST_URL, GEOCODING_URL, make_payload


# ------------------------------------------------------------------------------- extract
async def test_extract_requests_every_variable_and_window(mock_forecast):
    await extractor.fetch_forecast(-12.545, -55.711)
    params = mock_forecast.calls.last.request.url.params
    assert params["hourly"].split(",") == list(extractor.HOURLY_VARIABLES)
    assert (params["past_days"], params["forecast_days"]) == ("7", "7")
    assert params["timezone"] == "auto"


@pytest.mark.parametrize(
    "failure", [httpx.Response(503), httpx.Response(429), httpx.ConnectTimeout("slow")]
)
async def test_extract_retries_transient_failures(open_meteo, payload, failure):
    route = open_meteo.get(FORECAST_URL)
    route.side_effect = [failure, httpx.Response(200, json=payload)]
    assert await extractor.fetch_forecast(0, 0) == payload
    assert route.call_count == 2


async def test_extract_gives_up_after_the_configured_attempts(open_meteo):
    route = open_meteo.get(FORECAST_URL).mock(side_effect=httpx.ConnectError("down"))
    with pytest.raises(extractor.ExtractionError, match="after 3 attempts: ConnectError"):
        await extractor.fetch_forecast(0, 0)
    assert route.call_count == 3


async def test_extract_does_not_retry_client_errors(open_meteo):
    route = open_meteo.get(FORECAST_URL).mock(return_value=httpx.Response(400))
    with pytest.raises(extractor.ExtractionError, match="HTTP 400"):
        await extractor.fetch_forecast(0, 0)
    assert route.call_count == 1


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"hourly": {"time": []}}),
        httpx.Response(200, json=make_payload(precipitation=[0.0])),
        httpx.Response(200, json=make_payload(dew_point_2m=None)),
    ],
)
async def test_extract_rejects_malformed_payloads(open_meteo, response):
    open_meteo.get(FORECAST_URL).mock(return_value=response)
    with pytest.raises(extractor.ExtractionError):
        await extractor.fetch_forecast(0, 0)


async def test_search_without_matches_returns_empty_list(open_meteo):
    open_meteo.get(GEOCODING_URL).mock(return_value=httpx.Response(200, json={}))
    assert await extractor.search_places("zzzz") == []


# ----------------------------------------------------------------------------- transform
def test_transform_enriches_hourly_and_daily_series(payload):
    result = transform(payload)
    assert (len(result.hourly), len(result.daily)) == (336, 14)
    assert (result.values_imputed, result.rows_dropped) == (0, 0)
    assert not result.daily.isna().any().any()
    day = result.daily.iloc[0]
    assert (day["temp_min"], day["temp_max"], day["lwd_hours"]) == (21.0, 29.0, 12)
    assert day["et0"] == pytest.approx(4.8)
    assert day["water_balance"] == pytest.approx(-4.8)


def test_rolling_rain_needs_a_full_window():
    hourly = transform(make_payload(precipitation=[1.0] * 336)).hourly
    assert hourly["precip_24h"].iloc[:23].isna().all()
    assert hourly["precip_24h"].iloc[23] == pytest.approx(24)
    assert hourly["precip_72h"].iloc[70:72].tolist() == pytest.approx(
        [float("nan"), 72], nan_ok=True
    )


def test_short_gaps_are_filled_and_long_gaps_dropped():
    temperature = [20.0] * 336
    temperature[10:12] = [None, None]
    temperature[11 + 2] = 26.0
    temperature[100:104] = [None] * 4
    rain = [2.0] * 336
    rain[50] = None
    result = transform(make_payload(temperature_2m=temperature, precipitation=rain))
    assert result.values_imputed == 3
    assert result.rows_dropped == 4
    assert len(result.hourly) == 332
    assert result.hourly["precipitation"].iloc[50] == 0
    assert result.daily["hours_count"].min() == 20


def test_interpolation_is_linear_in_time():
    temperature = [20.0] * 336
    temperature[10:13] = [20.0, None, 24.0]
    assert transform(make_payload(temperature_2m=temperature)).hourly["temperature_2m"].iloc[
        11
    ] == pytest.approx(22)


def test_values_outside_physical_ranges_are_replaced():
    humidity = [70.0] * 336
    humidity[5] = 250.0
    result = transform(make_payload(relative_humidity_2m=humidity))
    assert result.values_imputed == 1
    assert result.hourly["relative_humidity_2m"].iloc[5] == pytest.approx(70)


def test_duplicate_and_unordered_timestamps_are_normalised(payload):
    hourly = {name: values[::-1] + values[:1] for name, values in payload["hourly"].items()}
    result = transform(payload | {"hourly": hourly})
    assert len(result.hourly) == 336
    assert result.hourly.index.is_monotonic_increasing


@pytest.mark.parametrize(
    "overrides", [{"temperature_2m": [None] * 336}, {"time": ["not a date"] * 336}]
)
def test_unusable_payloads_raise(overrides):
    with pytest.raises(TransformError):
        transform(make_payload(**overrides))


# -------------------------------------------------------------------- load and pipeline
def count(session, model) -> int:
    session.expire_all()
    return session.scalar(select(func.count()).select_from(model))


async def test_pipeline_persists_series_and_run_metadata(session, mock_forecast):
    location = loader.get_or_create_location(session, -12.545, -55.711)
    run = await pipeline.run_etl(location, "manual")
    assert (run.status, run.rows_processed, run.trigger) == ("success", 336, "manual")
    assert run.latency_ms >= 0 and run.finished_at >= run.started_at
    assert (count(session, HourlyRecord), count(session, DailyRecord)) == (336, 14)
    session.refresh(location)
    assert (location.timezone, location.utc_offset_seconds) == ("America/Cuiaba", -14400)


async def test_reload_updates_rows_instead_of_duplicating(session, open_meteo):
    route = open_meteo.get(FORECAST_URL)
    route.side_effect = [
        httpx.Response(200, json=make_payload()),
        httpx.Response(200, json=make_payload(wind_speed_10m=[9.0] * 336)),
    ]
    location = loader.get_or_create_location(session, 1, 1)
    await pipeline.sync_locations([location, location], "manual")
    assert count(session, HourlyRecord) == 336
    assert session.scalar(select(func.min(HourlyRecord.wind_speed_10m))) == 9.0


async def test_reload_keeps_complete_rolling_totals(session, open_meteo):
    """A later window starts mid-series and cannot recompute its first 72h totals."""
    earlier = make_payload(days=16, past_days=9, precipitation=[1.0] * 384)
    open_meteo.get(FORECAST_URL).side_effect = [
        httpx.Response(200, json=earlier),
        httpx.Response(200, json=make_payload(precipitation=[1.0] * 336)),
    ]
    location = loader.get_or_create_location(session, 1, 1)
    await pipeline.sync_locations([location, location], "manual")
    first = pd.Timestamp(make_payload()["hourly"]["time"][0]).to_pydatetime()
    row = session.get_one(HourlyRecord, (location.id, first))
    assert row.precip_24h == pytest.approx(24)


async def test_failed_run_is_logged_and_keeps_the_snapshot(session, open_meteo, payload):
    route = open_meteo.get(FORECAST_URL)
    route.side_effect = [httpx.Response(200, json=payload), httpx.Response(400)]
    location = loader.get_or_create_location(session, 1, 1)
    runs = await pipeline.sync_locations([location, location], "manual")
    assert [run.status for run in runs] == ["success", "failed"]
    assert "HTTP 400" in runs[1].error
    assert (count(session, HourlyRecord), count(session, EtlRun)) == (336, 2)


async def test_concurrent_requests_share_one_download(session, mock_forecast):
    location = loader.get_or_create_location(session, 1, 1)
    results = await asyncio.gather(*(pipeline.ensure_fresh(location) for _ in range(5)))
    assert results == [True] * 5
    assert mock_forecast.call_count == 1


async def test_expired_snapshot_is_refreshed(session, mock_forecast, expire_cache):
    location = loader.get_or_create_location(session, 1, 1)
    await pipeline.ensure_fresh(location)
    expire_cache()
    await pipeline.ensure_fresh(location)
    assert mock_forecast.call_count == 2


def test_nearby_coordinates_reuse_the_location(session):
    first = loader.get_or_create_location(session, -12.54501, -55.71101, "Sorriso")
    second = loader.get_or_create_location(session, -12.54549, -55.71149)
    assert first.id == second.id and second.name == "Sorriso"


async def test_scheduled_job_refreshes_presets(session, mock_forecast):
    loader.seed_presets(session)
    await scheduler.refresh_tracked_locations()
    assert mock_forecast.call_count == 3
    triggers = session.scalars(select(EtlRun.trigger).distinct()).all()
    assert triggers == ["scheduled"]


def test_tracked_locations_keep_presets_ahead_of_recent_ones(session):
    loader.seed_presets(session)
    for longitude in range(5):
        loader.get_or_create_location(session, 0, longitude)
    tracked = loader.tracked_locations(session, 4)
    assert [bool(location.preset_id) for location in tracked] == [True, True, True, False]
    assert tracked[-1].longitude == 4
    assert count(session, Location) == 8

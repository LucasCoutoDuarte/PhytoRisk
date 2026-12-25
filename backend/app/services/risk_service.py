"""Turns stored series into the dashboard payload for one location and crop."""

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Location, utcnow
from app.etl import loader
from app.services import agronomy_models as agronomy


class SnapshotUnavailable(LookupError):
    """There is no stored data covering today for this location."""


@dataclass(frozen=True)
class CropSeries:
    now: datetime
    daily: pd.DataFrame
    hourly: pd.DataFrame


def local_now(location: Location) -> datetime:
    """Local wall-clock time, matching the fixed offset Open-Meteo used for the series."""
    return utcnow() + timedelta(seconds=location.utc_offset_seconds)


def build_crop_series(session: Session, location: Location, crop: str) -> CropSeries:
    settings = get_settings()
    now = local_now(location)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=settings.past_days)
    end = today + timedelta(days=settings.forecast_days) - timedelta(seconds=1)

    # One extra day, when stored, lets a wet period that began before the window count.
    hourly = loader.read_hourly(session, location.id, start - timedelta(days=1), end)
    daily = loader.read_daily(session, location.id, start, end)
    if daily.empty or pd.Timestamp(today) not in daily.index:
        raise SnapshotUnavailable
    daily = agronomy.add_crop_indices(daily, hourly, agronomy.CROP_PROFILES[crop])
    daily["is_forecast"] = daily.index >= pd.Timestamp(today)
    return CropSeries(now, daily, hourly)


def _records(frame: pd.DataFrame) -> list[dict]:
    rounded = frame.round(2)
    return rounded.astype(object).where(rounded.notna(), None).to_dict("records")


def daily_records(series: CropSeries) -> list[dict]:
    frame = series.daily.reset_index()
    frame["date"] = frame["date"].dt.date
    return _records(frame)


def _kpis(series: CropSeries, spray: pd.DataFrame) -> dict:
    today = pd.Timestamp(series.now).normalize()
    current_hour = pd.Timestamp(series.now).floor("h")
    past = series.daily[series.daily.index < today]
    last_24h = series.hourly.loc[current_hour - pd.Timedelta(hours=23) : current_hour]
    score = float(series.daily.at[today, "risk_score"])
    vpd = series.hourly["vapour_pressure_deficit"].get(current_hour, np.nan)
    return {
        "risk_score": round(score, 1),
        "risk_level": agronomy.risk_level(score),
        "water_balance_7d": round(float(past["water_balance"].tail(7).sum()), 1),
        "precipitation_7d": round(float(past["precipitation"].tail(7).sum()), 1),
        "et0_7d": round(float(past["et0"].tail(7).sum()), 1),
        "lwd_24h": int(last_24h["is_wet"].sum()),
        "vpd_now": None if pd.isna(vpd) else round(float(vpd), 2),
        "gdd_7d": round(float(past["gdd"].tail(7).sum()), 1),
        "next_spray_window": agronomy.next_ideal_window(spray),
    }


def build_dashboard(session: Session, location: Location, crop: str, is_stale: bool) -> dict:
    series = build_crop_series(session, location, crop)
    profile = agronomy.CROP_PROFILES[crop]
    last_run = loader.last_successful_run(session, location.id)
    if last_run is None:
        raise SnapshotUnavailable

    first_hour = pd.Timestamp(series.now).floor("h")
    horizon = pd.Timedelta(hours=agronomy.DEFAULT_PARAMS.spray.horizon_hours - 1)
    spray = agronomy.classify_spray_hours(series.hourly.loc[first_hour : first_hour + horizon])

    return {
        "location": location,
        "crop": crop,
        "disease": profile.disease,
        "local_time": series.now.replace(microsecond=0),
        "data_updated_at": last_run.finished_at,
        "is_stale": is_stale,
        "risk_thresholds": agronomy.DEFAULT_PARAMS.risk,
        "kpis": _kpis(series, spray),
        "daily": daily_records(series),
        "spray": [
            {
                "time": hour.to_pydatetime(),
                "status": row["spray_status"],
                "reasons": row["spray_reasons"],
                "wind_speed": round(row["wind_speed_10m"], 1),
                "temperature": round(row["temperature_2m"], 1),
                "humidity": round(row["relative_humidity_2m"]),
                "delta_t": round(row["delta_t"], 1),
                "precipitation": round(row["precipitation"], 1),
            }
            for hour, row in spray.iterrows()
        ],
        "alerts": agronomy.build_alerts(series.daily, spray, profile, series.now),
    }

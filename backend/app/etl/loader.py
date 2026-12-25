"""Load: idempotent upserts into SQLite, ETL run log and snapshot freshness."""

from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.core.database import DailyRecord, EtlRun, HourlyRecord, Location, utcnow
from app.etl.transformer import TransformResult
from app.services.presets import PRESETS

COORDINATE_DECIMALS = 3  # about 100 m, far finer than the weather model grid


def get_or_create_location(
    session: Session,
    latitude: float,
    longitude: float,
    name: str | None = None,
    admin1: str | None = None,
    country: str | None = None,
) -> Location:
    lat, lon = round(latitude, COORDINATE_DECIMALS), round(longitude, COORDINATE_DECIMALS)
    location = session.scalar(
        select(Location).where(Location.latitude == lat, Location.longitude == lon)
    )
    if location is None:
        location = Location(latitude=lat, longitude=lon)
        session.add(location)
    if name and location.preset_id is None:
        location.name, location.admin1, location.country = name, admin1, country
    location.last_viewed_at = utcnow()
    session.commit()
    return location


def seed_presets(session: Session) -> None:
    for preset in PRESETS:
        location = get_or_create_location(
            session, preset.latitude, preset.longitude, preset.name, preset.admin1, preset.country
        )
        location.preset_id = preset.id
    session.commit()


def tracked_locations(session: Session, limit: int) -> list[Location]:
    """Presets first, then the most recently viewed locations."""
    query = (
        select(Location)
        .order_by(Location.preset_id.is_(None), Location.last_viewed_at.desc())
        .limit(limit)
    )
    return list(session.scalars(query))


def _upsert(session: Session, model, rows: list[dict], keep_if_null: tuple[str, ...] = ()) -> None:
    statement = insert(model)
    keys = [column.name for column in model.__table__.primary_key]
    updates = {
        column.name: (
            func.coalesce(statement.excluded[column.name], column)
            if column.name in keep_if_null
            else statement.excluded[column.name]
        )
        for column in model.__table__.columns
        if column.name not in keys
    }
    session.execute(statement.on_conflict_do_update(index_elements=keys, set_=updates), rows)


def _to_rows(frame: pd.DataFrame, location_id: int) -> list[dict]:
    flat = frame.reset_index()
    records = flat.astype(object).where(flat.notna(), None).to_dict("records")
    return [{"location_id": location_id, **record} for record in records]


def load_series(
    session: Session, location: Location, payload: dict, result: TransformResult
) -> int:
    """Upsert both series without committing. Returns the number of hourly rows written."""
    location.timezone = payload.get("timezone")
    location.utc_offset_seconds = int(payload.get("utc_offset_seconds") or 0)

    hourly_rows = _to_rows(result.hourly, location.id)
    # The first hours of each window lack a full 24h/72h look-back. Keep the totals that an
    # earlier run already computed for them.
    _upsert(session, HourlyRecord, hourly_rows, keep_if_null=("precip_24h", "precip_72h"))

    daily = result.daily.copy()
    daily.index = daily.index.date
    daily.index.name = "date"
    _upsert(session, DailyRecord, _to_rows(daily, location.id))
    return len(hourly_rows)


def last_successful_run(session: Session, location_id: int) -> EtlRun | None:
    return session.scalar(
        select(EtlRun)
        .where(EtlRun.location_id == location_id, EtlRun.status == "success")
        .order_by(EtlRun.finished_at.desc(), EtlRun.id.desc())
        .limit(1)
    )


def is_fresh(run: EtlRun | None, ttl_minutes: int) -> bool:
    return run is not None and utcnow() - run.finished_at < timedelta(minutes=ttl_minutes)


def _read(session: Session, model, time_column, location_id: int, start, end) -> pd.DataFrame:
    columns = [column for column in model.__table__.columns if column.name != "location_id"]
    rows = session.execute(
        select(*columns)
        .where(model.location_id == location_id, time_column >= start, time_column <= end)
        .order_by(time_column)
    )
    frame = pd.DataFrame(rows.all(), columns=[column.name for column in columns])
    frame[time_column.name] = pd.to_datetime(frame[time_column.name])
    return frame.set_index(time_column.name)


def read_hourly(session: Session, location_id: int, start: datetime, end: datetime) -> pd.DataFrame:
    return _read(session, HourlyRecord, HourlyRecord.ts_local, location_id, start, end)


def read_daily(session: Session, location_id: int, start: datetime, end: datetime) -> pd.DataFrame:
    return _read(session, DailyRecord, DailyRecord.date, location_id, start.date(), end.date())

"""SQLite engine, session factory and ORM tables."""

from collections.abc import Iterator
from datetime import UTC, datetime
from datetime import date as date_type
from pathlib import Path

from sqlalchemy import ForeignKey, UniqueConstraint, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import get_settings


def utcnow() -> datetime:
    """Current UTC time without tzinfo: SQLite does not store offsets."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Location(Base):
    __tablename__ = "locations"
    __table_args__ = (UniqueConstraint("latitude", "longitude"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str | None]
    admin1: Mapped[str | None]
    country: Mapped[str | None]
    latitude: Mapped[float]
    longitude: Mapped[float]
    timezone: Mapped[str | None]
    utc_offset_seconds: Mapped[int] = mapped_column(default=0)
    preset_id: Mapped[str | None]
    last_viewed_at: Mapped[datetime] = mapped_column(default=utcnow)


class HourlyRecord(Base):
    __tablename__ = "hourly_records"

    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), primary_key=True
    )
    ts_local: Mapped[datetime] = mapped_column(primary_key=True)
    temperature_2m: Mapped[float]
    relative_humidity_2m: Mapped[float]
    dew_point_2m: Mapped[float]
    precipitation: Mapped[float]
    wind_speed_10m: Mapped[float]
    et0_fao_evapotranspiration: Mapped[float]
    vapour_pressure_deficit: Mapped[float]
    delta_t: Mapped[float]
    is_wet: Mapped[bool]
    precip_24h: Mapped[float | None]
    precip_72h: Mapped[float | None]


class DailyRecord(Base):
    __tablename__ = "daily_records"

    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), primary_key=True
    )
    date: Mapped[date_type] = mapped_column(primary_key=True)
    temp_min: Mapped[float]
    temp_max: Mapped[float]
    temp_mean: Mapped[float]
    rh_mean: Mapped[float]
    precipitation: Mapped[float]
    et0: Mapped[float]
    water_balance: Mapped[float]
    vpd_mean: Mapped[float]
    vpd_max: Mapped[float]
    lwd_hours: Mapped[int]
    hours_count: Mapped[int]


class EtlRun(Base):
    __tablename__ = "etl_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(
        ForeignKey("locations.id", ondelete="CASCADE"), index=True
    )
    trigger: Mapped[str]
    status: Mapped[str]
    started_at: Mapped[datetime] = mapped_column(index=True)
    finished_at: Mapped[datetime]
    latency_ms: Mapped[int]
    rows_processed: Mapped[int] = mapped_column(default=0)
    values_imputed: Mapped[int] = mapped_column(default=0)
    rows_dropped: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]


def _build_engine(url: str):
    database = make_url(url).database
    if database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_pragmas(connection, _record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

    return engine


engine = _build_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session

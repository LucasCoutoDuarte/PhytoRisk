"""API contracts."""

from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

# Kept in step with agronomy_models.CROP_PROFILES by test_profiles_match_the_api_contract.
Crop = Literal[
    "soybean", "corn", "sugarcane", "coffee", "cotton", "orange", "rice",
    "cassava", "banana", "tobacco", "cocoa", "tomato", "bean", "wheat",
]  # fmt: skip
RiskLevel = Literal["low", "moderate", "high", "critical"]
SprayStatus = Literal["ideal", "caution", "unsuitable"]

# Stored without offset but always UTC, so the offset is restored on the way out.
UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda value: value.replace(tzinfo=UTC).isoformat(), return_type=str),
]


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PlaceOut(BaseModel):
    name: str
    admin1: str | None = None
    country: str | None = None
    latitude: float
    longitude: float


class LocationOut(OrmModel):
    id: int
    name: str | None
    admin1: str | None
    country: str | None
    latitude: float
    longitude: float
    timezone: str | None


class PresetOut(PlaceOut):
    id: str
    crop: Crop
    risk_score: float | None
    risk_level: RiskLevel | None


class SprayWindow(BaseModel):
    start: datetime
    end: datetime
    hours: int


class Kpis(BaseModel):
    risk_score: float
    risk_level: RiskLevel
    water_balance_7d: float
    precipitation_7d: float
    et0_7d: float
    lwd_24h: int
    vpd_now: float | None
    gdd_7d: float
    next_spray_window: SprayWindow | None


class DailyPoint(BaseModel):
    date: date
    is_forecast: bool
    risk_score: float
    risk_level: RiskLevel
    wet_period_hours: float | None
    wet_period_temp: float | None
    lwd_hours: int
    temp_min: float
    temp_max: float
    temp_mean: float
    rh_mean: float
    precipitation: float
    et0: float
    water_balance: float
    water_balance_cum: float
    vpd_mean: float
    vpd_max: float
    gdd: float
    gdd_cum: float


class SprayHour(BaseModel):
    time: datetime
    status: SprayStatus
    reasons: list[str]
    wind_speed: float
    temperature: float
    humidity: float
    delta_t: float
    precipitation: float


class Alert(BaseModel):
    code: str
    severity: RiskLevel
    date: date | None
    params: dict[str, Any]


class RiskThresholdsOut(OrmModel):
    moderate: float
    high: float
    critical: float


class RiskResponse(BaseModel):
    location: LocationOut
    crop: Crop
    disease: str
    local_time: datetime
    data_updated_at: UtcDatetime
    is_stale: bool
    risk_thresholds: RiskThresholdsOut
    kpis: Kpis
    daily: list[DailyPoint]
    spray: list[SprayHour]
    alerts: list[Alert]


class SyncRequest(BaseModel):
    """Without coordinates, every tracked location is refreshed."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class EtlRunOut(OrmModel):
    id: int
    location_id: int
    trigger: str
    status: Literal["success", "failed"]
    started_at: UtcDatetime
    finished_at: UtcDatetime
    latency_ms: int
    rows_processed: int
    values_imputed: int
    rows_dropped: int
    error: str | None


class EtlStatus(BaseModel):
    health: Literal["healthy", "degraded", "down", "idle"]
    last_run: EtlRunOut | None
    last_success_at: UtcDatetime | None
    runs_24h: int
    success_rate_24h: float | None
    scheduler_enabled: bool
    interval_minutes: int
    next_run_at: datetime | None
    recent_runs: list[EtlRunOut]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool

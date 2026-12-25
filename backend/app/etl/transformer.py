"""Transform: clean the raw payload and derive hourly and daily series with Pandas."""

from dataclasses import dataclass
from typing import Any

import pandas as pd

from app.etl.extractor import HOURLY_VARIABLES
from app.services import agronomy_models as agronomy

# Values outside these ranges are treated as sensor/model errors and become null.
PHYSICAL_RANGES: dict[str, tuple[float, float]] = {
    "temperature_2m": (-60, 60),
    "relative_humidity_2m": (0, 100),
    "dew_point_2m": (-80, 40),
    "precipitation": (0, 400),
    "wind_speed_10m": (0, 400),
    "et0_fao_evapotranspiration": (0, 3),
    "vapour_pressure_deficit": (0, 15),
}
MAX_GAP_HOURS = 3


class TransformError(ValueError):
    """The payload has no usable rows."""


@dataclass(frozen=True)
class TransformResult:
    hourly: pd.DataFrame
    daily: pd.DataFrame
    values_imputed: int
    rows_dropped: int


def _parse(payload: dict[str, Any]) -> pd.DataFrame:
    raw = payload["hourly"]
    frame = pd.DataFrame({name: raw[name] for name in HOURLY_VARIABLES})
    frame = frame.apply(pd.to_numeric, errors="coerce").astype("float64")
    frame.index = pd.DatetimeIndex(pd.to_datetime(raw["time"], errors="coerce"), name="ts_local")
    frame = frame[frame.index.notna()]
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    if frame.empty:
        raise TransformError("No valid timestamps in the payload")
    return frame.asfreq("h")  # makes missing hours explicit


def _fill_short_gaps(series: pd.Series) -> pd.Series:
    """Fill interior gaps of up to MAX_GAP_HOURS; leave longer ones entirely null.

    Continuous variables are interpolated. Rain is not continuous, so its gaps become 0.
    """
    missing = series.isna()
    gap_id = (missing != missing.shift()).cumsum()
    gap_size = missing.groupby(gap_id).transform("sum")
    filled = (
        series.fillna(0.0)
        if series.name == "precipitation"
        else series.interpolate(method="time", limit_area="inside")
    )
    return series.where(~(missing & (gap_size <= MAX_GAP_HOURS)), filled)


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, int, int]:
    """Return the clean frame, the number of imputed values and of dropped rows."""
    checked = raw.copy()
    for name, (low, high) in PHYSICAL_RANGES.items():
        checked[name] = checked[name].where(checked[name].between(low, high))
    filled = checked.apply(_fill_short_gaps)
    result = filled.dropna()
    if result.empty:
        raise TransformError("No usable rows after cleaning")
    imputed = int(checked.loc[result.index].isna().sum().sum())
    return result, imputed, len(raw) - len(result)


def enrich_hourly(clean_frame: pd.DataFrame) -> pd.DataFrame:
    frame = clean_frame.copy()
    frame["delta_t"] = agronomy.delta_t(frame["temperature_2m"], frame["relative_humidity_2m"])
    frame["is_wet"] = agronomy.leaf_wetness(frame)
    # Left null until a full window exists, so partial sums never pass for real totals.
    rain = frame["precipitation"].asfreq("h")
    for hours in (24, 72):
        rolling = rain.rolling(hours, min_periods=hours).sum().clip(lower=0)
        frame[f"precip_{hours}h"] = rolling.reindex(frame.index)
    return frame


def aggregate_daily(hourly: pd.DataFrame) -> pd.DataFrame:
    daily = hourly.groupby(hourly.index.normalize()).agg(
        temp_min=("temperature_2m", "min"),
        temp_max=("temperature_2m", "max"),
        temp_mean=("temperature_2m", "mean"),
        rh_mean=("relative_humidity_2m", "mean"),
        precipitation=("precipitation", "sum"),
        et0=("et0_fao_evapotranspiration", "sum"),
        vpd_mean=("vapour_pressure_deficit", "mean"),
        vpd_max=("vapour_pressure_deficit", "max"),
        lwd_hours=("is_wet", "sum"),
        hours_count=("temperature_2m", "size"),
    )
    daily.index.name = "date"
    daily["water_balance"] = agronomy.water_balance(daily["precipitation"], daily["et0"])
    return daily


def transform(payload: dict[str, Any]) -> TransformResult:
    cleaned, imputed, dropped = clean(_parse(payload))
    hourly = enrich_hourly(cleaned)
    return TransformResult(hourly, aggregate_daily(hourly), imputed, dropped)

"""Agronomic and phytosanitary models.

Every function is pure and vectorised over Pandas/NumPy, and every threshold lives in one
of the parameter dataclasses below. Optimum temperature ranges and the ideal spraying
window come from the product specification. The remaining cut-offs are heuristics for
decision support and have not been calibrated against field trials.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

HOUR = pd.Timedelta(hours=1)


# --------------------------------------------------------------------------- parameters
@dataclass(frozen=True)
class LeafWetnessParams:
    rh_min: float = 90.0
    dew_point_depression_max: float = 2.0
    precipitation_min: float = 0.1


@dataclass(frozen=True)
class CropProfile:
    """Infection response of one crop/disease pair, plus its GDD base temperature."""

    crop: str
    disease: str
    temp_min: float
    temp_opt_low: float
    temp_opt_high: float
    temp_max: float
    lwd_min: float
    lwd_opt: float
    gdd_base: float
    # Contribution of a daytime wet hour. Below 1.0 the model favours night-time wetness.
    daytime_weight: float = 1.0
    night_start_hour: int = 18
    night_end_hour: int = 7


@dataclass(frozen=True)
class RiskThresholds:
    moderate: float = 25.0
    high: float = 50.0
    critical: float = 75.0


@dataclass(frozen=True)
class SprayParams:
    wind_ideal: tuple[float, float] = (3.0, 10.0)
    wind_limit: tuple[float, float] = (1.0, 15.0)
    delta_t_ideal: tuple[float, float] = (2.0, 8.0)
    delta_t_limit: tuple[float, float] = (1.0, 10.0)
    rain_max: float = 0.1
    horizon_hours: int = 48
    min_window_hours: int = 2


@dataclass(frozen=True)
class AlertParams:
    disease_horizon_hours: int = 72
    water_window_days: int = 7
    deficit_severe_mm: float = -30.0
    deficit_moderate_mm: float = -15.0
    # Hours outside the ideal range, within the spray horizon, needed to raise an alert.
    spray_hours_moderate: int = 6
    spray_hours_high: int = 18


@dataclass(frozen=True)
class AgronomyParams:
    wetness: LeafWetnessParams = field(default_factory=LeafWetnessParams)
    risk: RiskThresholds = field(default_factory=RiskThresholds)
    spray: SprayParams = field(default_factory=SprayParams)
    alerts: AlertParams = field(default_factory=AlertParams)


DEFAULT_PARAMS = AgronomyParams()

# Brazil's main crops by value of production, each with the foliar disease whose infection
# is most tightly driven by leaf wetness and temperature. Ranges come from published
# literature for each pathogen; they are NOT calibrated against field trials. Treat every
# number here as a starting point to tune with local scouting data.
CROP_PROFILES: dict[str, CropProfile] = {
    # Phakopsora pachyrhizi
    "soybean": CropProfile(
        crop="soybean", disease="asian_rust",
        temp_min=10, temp_opt_low=18, temp_opt_high=26, temp_max=32,
        lwd_min=6, lwd_opt=12, gdd_base=10,
    ),
    # Exserohilum turcicum
    "corn": CropProfile(
        crop="corn", disease="turcicum_blight",
        temp_min=10, temp_opt_low=18, temp_opt_high=27, temp_max=33,
        lwd_min=6, lwd_opt=12, gdd_base=10,
    ),
    # Puccinia kuehnii
    "sugarcane": CropProfile(
        crop="sugarcane", disease="orange_rust",
        temp_min=12, temp_opt_low=20, temp_opt_high=25, temp_max=32,
        lwd_min=8, lwd_opt=14, gdd_base=18,
    ),
    # Hemileia vastatrix and Cercospora coffeicola; spores land mostly on night dew
    "coffee": CropProfile(
        crop="coffee", disease="rust_cercospora",
        temp_min=12, temp_opt_low=18, temp_opt_high=24, temp_max=30,
        lwd_min=6, lwd_opt=14, gdd_base=10.5, daytime_weight=0.5,
    ),
    # Ramularia areola
    "cotton": CropProfile(
        crop="cotton", disease="ramularia",
        temp_min=12, temp_opt_low=25, temp_opt_high=30, temp_max=35,
        lwd_min=8, lwd_opt=16, gdd_base=15,
    ),
    # Phyllosticta citricarpa
    "orange": CropProfile(
        crop="orange", disease="citrus_black_spot",
        temp_min=15, temp_opt_low=24, temp_opt_high=29, temp_max=35,
        lwd_min=10, lwd_opt=18, gdd_base=13,
    ),
    # Pyricularia oryzae
    "rice": CropProfile(
        crop="rice", disease="rice_blast",
        temp_min=12, temp_opt_low=24, temp_opt_high=28, temp_max=33,
        lwd_min=8, lwd_opt=14, gdd_base=10,
    ),
    # Cercosporidium henningsii
    "cassava": CropProfile(
        crop="cassava", disease="brown_leaf_spot",
        temp_min=14, temp_opt_low=22, temp_opt_high=28, temp_max=35,
        lwd_min=8, lwd_opt=16, gdd_base=13,
    ),
    # Pseudocercospora fijiensis
    "banana": CropProfile(
        crop="banana", disease="black_sigatoka",
        temp_min=15, temp_opt_low=25, temp_opt_high=28, temp_max=35,
        lwd_min=8, lwd_opt=16, gdd_base=14,
    ),
    # Peronospora tabacina; a cool-weather, night-dew disease
    "tobacco": CropProfile(
        crop="tobacco", disease="blue_mould",
        temp_min=5, temp_opt_low=15, temp_opt_high=23, temp_max=30,
        lwd_min=6, lwd_opt=12, gdd_base=10, daytime_weight=0.6,
    ),
    # Moniliophthora perniciosa; basidiospores are released mostly at night
    "cocoa": CropProfile(
        crop="cocoa", disease="witches_broom",
        temp_min=15, temp_opt_low=23, temp_opt_high=27, temp_max=32,
        lwd_min=8, lwd_opt=16, gdd_base=18, daytime_weight=0.7,
    ),
    # Phytophthora infestans
    "tomato": CropProfile(
        crop="tomato", disease="late_blight",
        temp_min=5, temp_opt_low=15, temp_opt_high=23, temp_max=28,
        lwd_min=6, lwd_opt=10, gdd_base=10,
    ),
    # Sclerotinia sclerotiorum
    "bean": CropProfile(
        crop="bean", disease="white_mould",
        temp_min=5, temp_opt_low=13, temp_opt_high=24, temp_max=30,
        lwd_min=8, lwd_opt=16, gdd_base=10,
    ),
    # Drechslera tritici-repentis and Alternaria spp.
    "wheat": CropProfile(
        crop="wheat", disease="leaf_spot",
        temp_min=10, temp_opt_low=20, temp_opt_high=28, temp_max=35,
        lwd_min=8, lwd_opt=18, gdd_base=5,
    ),
}  # fmt: skip


# ------------------------------------------------------------------- psychrometry / LWD
def wet_bulb_temperature(temperature: pd.Series, humidity: pd.Series) -> pd.Series:
    """Wet-bulb temperature (deg C) from Stull (2011), at standard sea-level pressure."""
    rh = humidity.clip(5, 99)  # range in which the regression is valid
    return (
        temperature * np.arctan(0.151977 * np.sqrt(rh + 8.313659))
        + np.arctan(temperature + rh)
        - np.arctan(rh - 1.676331)
        + 0.00391838 * rh**1.5 * np.arctan(0.023101 * rh)
        - 4.686035
    )


def delta_t(temperature: pd.Series, humidity: pd.Series) -> pd.Series:
    """Delta T: dry-bulb minus wet-bulb temperature (deg C), never negative."""
    return (temperature - wet_bulb_temperature(temperature, humidity)).clip(lower=0)


def leaf_wetness(
    hourly: pd.DataFrame, params: LeafWetnessParams = DEFAULT_PARAMS.wetness
) -> pd.Series:
    """True for each hour in which the canopy is estimated to be wet."""
    depression = hourly["temperature_2m"] - hourly["dew_point_2m"]
    return (
        (hourly["relative_humidity_2m"] >= params.rh_min)
        | (depression <= params.dew_point_depression_max)
        | (hourly["precipitation"] > params.precipitation_min)
    )


# ------------------------------------------------------------------------ disease risk
def temperature_factor(temperature: pd.Series, profile: CropProfile) -> np.ndarray:
    """Trapezoid: 1 inside the optimum range, falling linearly to 0 at the limits."""
    return np.interp(
        temperature,
        [profile.temp_min, profile.temp_opt_low, profile.temp_opt_high, profile.temp_max],
        [0.0, 1.0, 1.0, 0.0],
    )


def wetness_factor(hours: pd.Series, profile: CropProfile) -> pd.Series:
    """Linear ramp from 0 at `lwd_min` to 1 at `lwd_opt` consecutive wet hours."""
    return ((hours - profile.lwd_min) / (profile.lwd_opt - profile.lwd_min)).clip(0, 1)


def hourly_infection_risk(hourly: pd.DataFrame, profile: CropProfile) -> pd.DataFrame:
    """Risk score (0-100) at each hour of the wet period in progress.

    `hourly` needs a sorted DatetimeIndex and the columns `temperature_2m` and `is_wet`.
    Wet periods carry over midnight; a missing hour ends the period.
    """
    wet = hourly["is_wet"].astype(bool)
    gap = hourly.index.to_series().diff() > HOUR
    period = ((wet != wet.shift()) | gap).cumsum()

    hour = hourly.index.hour
    is_night = (hour >= profile.night_start_hour) | (hour < profile.night_end_hour)
    weight = pd.Series(np.where(is_night, 1.0, profile.daytime_weight), index=hourly.index)

    wet_hours = weight.where(wet, 0.0).groupby(period).cumsum()
    elapsed = wet.astype(int).groupby(period).cumsum()
    temp_sum = hourly["temperature_2m"].where(wet, 0.0).groupby(period).cumsum()
    wet_temp = temp_sum / elapsed.where(elapsed > 0)

    score = 100 * wetness_factor(wet_hours, profile) * temperature_factor(wet_temp, profile)
    return pd.DataFrame(
        {
            "risk_score": score.where(wet, 0.0),
            "wet_period_hours": wet_hours,
            "wet_period_temp": wet_temp,
        }
    )


def daily_infection_risk(hourly: pd.DataFrame, profile: CropProfile) -> pd.DataFrame:
    """Worst hourly score of each day, with the wet period that produced it.

    Ties, common when the score is 0, go to the longest wet period.
    """
    risk = hourly_infection_risk(hourly, profile)
    risk["date"] = risk.index.normalize()
    ranked = risk.sort_values(["date", "risk_score", "wet_period_hours"], kind="stable")
    return ranked.groupby("date").tail(1).set_index("date")


def risk_level(score: float, thresholds: RiskThresholds = DEFAULT_PARAMS.risk) -> str:
    if score >= thresholds.critical:
        return "critical"
    if score >= thresholds.high:
        return "high"
    if score >= thresholds.moderate:
        return "moderate"
    return "low"


# ---------------------------------------------------------------------- water and heat
def water_balance(precipitation: pd.Series, et0: pd.Series) -> pd.Series:
    """Daily balance in mm. Uses reference ET0, so no crop coefficient (Kc) is applied."""
    return precipitation - et0


def growing_degree_days(
    temp_min: pd.Series, temp_max: pd.Series, base_temperature: float
) -> pd.Series:
    return ((temp_min + temp_max) / 2 - base_temperature).clip(lower=0)


def add_crop_indices(
    daily: pd.DataFrame, hourly: pd.DataFrame, profile: CropProfile
) -> pd.DataFrame:
    """Attach the crop-dependent and accumulated indices to the stored daily series."""
    result = daily.join(daily_infection_risk(hourly, profile), how="left")
    result["risk_score"] = result["risk_score"].fillna(0.0)
    result["risk_level"] = result["risk_score"].map(risk_level)
    result["water_balance_cum"] = result["water_balance"].cumsum()
    result["gdd"] = growing_degree_days(result["temp_min"], result["temp_max"], profile.gdd_base)
    result["gdd_cum"] = result["gdd"].cumsum()
    return result


# ---------------------------------------------------------------------------- spraying
def classify_spray_hours(
    hourly: pd.DataFrame, params: SprayParams = DEFAULT_PARAMS.spray
) -> pd.DataFrame:
    """Classify each hour as `ideal`, `caution` or `unsuitable`, and say why."""
    wind, dt = hourly["wind_speed_10m"], hourly["delta_t"]
    rain = hourly["precipitation"] > params.rain_max

    reasons = pd.DataFrame(
        {
            "rain": rain,
            "wind_low": wind < params.wind_ideal[0],
            "wind_high": wind > params.wind_ideal[1],
            "delta_t_low": dt < params.delta_t_ideal[0],
            "delta_t_high": dt > params.delta_t_ideal[1],
        }
    )
    unsuitable = rain | ~wind.between(*params.wind_limit) | ~dt.between(*params.delta_t_limit)
    ideal = ~reasons.any(axis=1)

    return hourly.assign(
        spray_status=np.select([unsuitable, ideal], ["unsuitable", "ideal"], "caution"),
        spray_reasons=[
            [name for name, active in zip(reasons.columns, row, strict=True) if active]
            for row in reasons.to_numpy()
        ],
    )


def next_ideal_window(
    spray: pd.DataFrame, params: SprayParams = DEFAULT_PARAMS.spray
) -> dict | None:
    """First run of at least `min_window_hours` consecutive ideal hours."""
    ideal = spray["spray_status"] == "ideal"
    gap = spray.index.to_series().diff() > HOUR
    run = ((ideal != ideal.shift()) | gap).cumsum()
    for _, block in spray[ideal].groupby(run[ideal]):
        if len(block) >= params.min_window_hours:
            return {
                "start": block.index[0].to_pydatetime(),
                "end": (block.index[-1] + HOUR).to_pydatetime(),
                "hours": len(block),
            }
    return None


# ------------------------------------------------------------------------------ alerts
SEVERITY_ORDER = {"critical": 0, "high": 1, "moderate": 2, "low": 3}


def _disease_alert(daily, profile, now, params) -> dict | None:
    horizon = now + timedelta(hours=params.alerts.disease_horizon_hours)
    upcoming = daily.loc[pd.Timestamp(now).normalize() : pd.Timestamp(horizon)]
    if upcoming.empty:
        return None
    peak = upcoming.loc[upcoming["risk_score"].idxmax()]
    level = risk_level(peak["risk_score"], params.risk)
    if level not in ("high", "critical"):
        return None
    return {
        "code": "disease_risk",
        "severity": level,
        "date": peak.name.date(),
        "params": {
            "disease": profile.disease,
            "horizon_hours": params.alerts.disease_horizon_hours,
            "score": round(float(peak["risk_score"])),
            "wet_hours": round(float(peak["wet_period_hours"]), 1),
            "temperature": round(float(peak["wet_period_temp"]), 1),
        },
    }


def _water_alert(daily, now, params) -> dict | None:
    """Worst of the last 7 complete days and the next 7 days, today included."""
    today = pd.Timestamp(now).normalize()
    span = pd.Timedelta(days=params.alerts.water_window_days)
    day = pd.Timedelta(days=1)
    windows = {
        "observed": daily.loc[today - span : today - day],
        "forecast": daily.loc[today : today + span - day],
    }
    totals = {name: frame["water_balance"].sum() for name, frame in windows.items()}
    period = min(totals, key=totals.get)
    balance = float(totals[period])
    if balance > params.alerts.deficit_moderate_mm:
        return None
    severe = balance <= params.alerts.deficit_severe_mm
    return {
        "code": "water_deficit",
        "severity": "high" if severe else "moderate",
        "date": None,
        "params": {
            "period": period,
            "balance": round(balance, 1),
            "precipitation": round(float(windows[period]["precipitation"].sum()), 1),
            "et0": round(float(windows[period]["et0"].sum()), 1),
            "days": len(windows[period]),
        },
    }


def _spray_alerts(spray, params) -> list[dict]:
    if spray.empty:
        return []
    alerts = []
    checks = (
        ("spray_drift", "wind_speed_10m", params.spray.wind_ideal[1]),
        ("spray_evaporation", "delta_t", params.spray.delta_t_ideal[1]),
    )
    for code, column, limit in checks:
        exceeding = spray[spray[column] > limit]
        hours = len(exceeding)
        if hours < params.alerts.spray_hours_moderate:
            continue
        alerts.append(
            {
                "code": code,
                "severity": "high" if hours >= params.alerts.spray_hours_high else "moderate",
                "date": exceeding.index[0].date(),
                "params": {
                    "hours": hours,
                    "limit": limit,
                    "peak": round(float(exceeding[column].max()), 1),
                },
            }
        )
    if next_ideal_window(spray, params.spray) is None:
        alerts.append(
            {
                "code": "no_spray_window",
                "severity": "moderate",
                "date": None,
                "params": {"hours": len(spray), "min_hours": params.spray.min_window_hours},
            }
        )
    return alerts


def build_alerts(
    daily: pd.DataFrame,
    spray: pd.DataFrame,
    profile: CropProfile,
    now: datetime,
    params: AgronomyParams = DEFAULT_PARAMS,
) -> list[dict]:
    """Language-neutral alerts (code + parameters), most severe first."""
    alerts = [
        _disease_alert(daily, profile, now, params),
        _water_alert(daily, now, params),
        *_spray_alerts(spray, params),
    ]
    return sorted(filter(None, alerts), key=lambda alert: SEVERITY_ORDER[alert["severity"]])

from datetime import datetime
from typing import get_args

import numpy as np
import pandas as pd
import pytest

from app.schemas import Crop
from app.services import agronomy_models as agro

SOY, WHEAT, COFFEE = (agro.CROP_PROFILES[crop] for crop in ("soybean", "wheat", "coffee"))
ALL_PROFILES = list(agro.CROP_PROFILES.values())


def wet_series(wet: list[bool], temperature: float = 22.0, start="2026-01-10 18:00"):
    index = pd.date_range(start, periods=len(wet), freq="h")
    return pd.DataFrame({"temperature_2m": temperature, "is_wet": wet}, index=index)


def spray_frame(wind=6.0, dt=5.0, rain=0.0, hours=1):
    index = pd.date_range("2026-01-10 06:00", periods=hours, freq="h")
    return pd.DataFrame({"wind_speed_10m": wind, "delta_t": dt, "precipitation": rain}, index=index)


# ------------------------------------------------------------------------ crop catalogue
def test_profiles_match_the_api_contract():
    """The Crop literal is what the API validates against; it must list every profile."""
    assert set(get_args(Crop)) == set(agro.CROP_PROFILES)


@pytest.mark.parametrize("profile", ALL_PROFILES, ids=lambda profile: profile.crop)
def test_every_profile_is_internally_consistent(profile):
    assert profile.temp_min <= profile.temp_opt_low <= profile.temp_opt_high <= profile.temp_max
    assert 0 < profile.lwd_min < profile.lwd_opt
    assert 0 < profile.daytime_weight <= 1
    # The GDD base is a crop growth parameter and is unrelated to the disease range:
    # several crops keep growing below the temperature at which their pathogen infects.
    assert 0 < profile.gdd_base < 25
    assert agro.CROP_PROFILES[profile.crop] is profile


@pytest.mark.parametrize("profile", ALL_PROFILES, ids=lambda profile: profile.crop)
def test_every_profile_peaks_inside_its_optimum_and_scores_zero_outside(profile):
    """A wet period long enough, at the optimum, is critical; too cold or too hot is not."""
    hours = [True] * (int(profile.lwd_opt) + 1)
    optimum = (profile.temp_opt_low + profile.temp_opt_high) / 2
    at_optimum = agro.hourly_infection_risk(wet_series(hours, optimum, "2026-01-10 19:00"), profile)
    assert agro.risk_level(at_optimum["risk_score"].max()) == "critical"
    for temperature in (profile.temp_min - 1, profile.temp_max + 1):
        outside = agro.hourly_infection_risk(wet_series(hours, temperature), profile)
        assert outside["risk_score"].max() == 0


# ------------------------------------------------------------------ psychrometry and LWD
def test_wet_bulb_matches_the_worked_example_in_stull_2011():
    result = agro.wet_bulb_temperature(pd.Series([20.0]), pd.Series([50.0]))
    assert result.iloc[0] == pytest.approx(13.7, abs=0.05)


def test_delta_t_is_near_zero_at_saturation_and_grows_as_air_dries():
    values = agro.delta_t(pd.Series([25.0] * 3), pd.Series([100.0, 60.0, 30.0]))
    assert 0 <= values.iloc[0] < 0.5
    assert values.is_monotonic_increasing


@pytest.mark.parametrize(
    ("humidity", "dew_point", "rain", "expected"),
    [
        (90, 10, 0.0, True),  # humidity threshold is inclusive
        (89.9, 10, 0.0, False),
        (50, 23.0, 0.0, True),  # depression of exactly 2.0
        (50, 22.9, 0.0, False),
        (50, 10, 0.1, False),  # rain threshold is exclusive
        (50, 10, 0.2, True),
    ],
)
def test_leaf_wetness_thresholds(humidity, dew_point, rain, expected):
    frame = pd.DataFrame(
        {
            "temperature_2m": [25.0],
            "relative_humidity_2m": [humidity],
            "dew_point_2m": [dew_point],
            "precipitation": [rain],
        }
    )
    assert bool(agro.leaf_wetness(frame).iloc[0]) is expected


# -------------------------------------------------------------------------- disease risk
@pytest.mark.parametrize(
    ("temperature", "expected"),
    [(5, 0), (10, 0), (14, 0.5), (18, 1), (26, 1), (29, 0.5), (32, 0), (40, 0)],
)
def test_temperature_factor_is_a_trapezoid(temperature, expected):
    assert agro.temperature_factor(pd.Series([temperature]), SOY)[0] == pytest.approx(expected)


@pytest.mark.parametrize(("hours", "expected"), [(0, 0), (6, 0), (9, 0.5), (12, 1), (30, 1)])
def test_wetness_factor_is_a_clipped_ramp(hours, expected):
    assert agro.wetness_factor(pd.Series([hours]), SOY).iloc[0] == pytest.approx(expected)


def test_long_wet_period_at_optimum_temperature_is_critical():
    risk = agro.hourly_infection_risk(wet_series([True] * 12), SOY)
    assert risk["risk_score"].iloc[-1] == pytest.approx(100)
    assert agro.risk_level(risk["risk_score"].iloc[-1]) == "critical"


def test_dry_hour_restarts_the_consecutive_count():
    risk = agro.hourly_infection_risk(wet_series([True] * 6 + [False] + [True] * 6), SOY)
    assert risk["wet_period_hours"].iloc[-1] == 6
    assert risk["risk_score"].max() == 0


def test_missing_hour_ends_the_wet_period():
    frame = wet_series([True] * 14).drop(pd.Timestamp("2026-01-11 01:00"))
    risk = agro.hourly_infection_risk(frame, SOY)
    assert risk["wet_period_hours"].max() == 7


def test_wet_period_carries_over_midnight():
    daily = agro.daily_infection_risk(wet_series([True] * 12), SOY)
    assert daily["wet_period_hours"].tolist() == [6, 12]
    assert daily["risk_score"].tolist() == pytest.approx([0, 100])


def test_temperature_is_averaged_over_the_wet_period_only():
    frame = wet_series([False] + [True] * 12)
    frame.iloc[0, 0] = 45.0
    assert agro.daily_infection_risk(frame, SOY)["wet_period_temp"].iloc[-1] == pytest.approx(22)


def test_coffee_counts_daytime_wetness_at_half_weight():
    night = agro.hourly_infection_risk(wet_series([True] * 10, start="2026-01-10 20:00"), COFFEE)
    day = agro.hourly_infection_risk(wet_series([True] * 10, start="2026-01-10 07:00"), COFFEE)
    assert night["wet_period_hours"].iloc[-1] == 10
    assert day["wet_period_hours"].iloc[-1] == 5
    assert day["risk_score"].max() == 0 < night["risk_score"].max()


def test_dry_series_scores_zero_without_nulls():
    daily = agro.daily_infection_risk(wet_series([False] * 48), WHEAT)
    assert (daily["risk_score"] == 0).all()


@pytest.mark.parametrize(
    ("score", "level"),
    [
        (0, "low"),
        (24.9, "low"),
        (25, "moderate"),
        (50, "high"),
        (75, "critical"),
        (100, "critical"),
    ],
)
def test_risk_level_boundaries(score, level):
    assert agro.risk_level(score) == level


# ------------------------------------------------------------------------ water and heat
def test_water_balance_is_rain_minus_et0():
    result = agro.water_balance(pd.Series([10.0, 0.0]), pd.Series([4.0, 5.0]))
    assert result.tolist() == [6.0, -5.0]


def test_growing_degree_days_never_go_negative():
    result = agro.growing_degree_days(pd.Series([20.0, 2.0]), pd.Series([30.0, 8.0]), 10)
    assert result.tolist() == [15.0, 0.0]


# ------------------------------------------------------------------------------ spraying
@pytest.mark.parametrize(
    ("conditions", "status", "reasons"),
    [
        ({}, "ideal", []),
        ({"wind": 3.0, "dt": 2.0}, "ideal", []),
        ({"wind": 10.0, "dt": 8.0}, "ideal", []),
        ({"wind": 12.0}, "caution", ["wind_high"]),
        ({"wind": 2.0}, "caution", ["wind_low"]),
        ({"dt": 9.0}, "caution", ["delta_t_high"]),
        ({"wind": 15.1}, "unsuitable", ["wind_high"]),
        ({"wind": 0.5}, "unsuitable", ["wind_low"]),
        ({"dt": 10.5}, "unsuitable", ["delta_t_high"]),
        ({"dt": 0.5}, "unsuitable", ["delta_t_low"]),
        ({"rain": 0.5}, "unsuitable", ["rain"]),
    ],
)
def test_spray_classification(conditions, status, reasons):
    row = agro.classify_spray_hours(spray_frame(**conditions)).iloc[0]
    assert (row["spray_status"], row["spray_reasons"]) == (status, reasons)


def test_next_window_skips_isolated_ideal_hours():
    wind = [6, 20, 20, 6, 6, 6, 20]
    window = agro.next_ideal_window(agro.classify_spray_hours(spray_frame(wind=wind, hours=7)))
    assert window == {
        "start": datetime(2026, 1, 10, 9),
        "end": datetime(2026, 1, 10, 12),
        "hours": 3,
    }


def test_no_window_when_conditions_never_fit():
    assert agro.next_ideal_window(agro.classify_spray_hours(spray_frame(wind=20, hours=48))) is None


# -------------------------------------------------------------------------------- alerts
def alert_daily(risk=0.0, balance=0.0):
    index = pd.date_range("2026-01-03", periods=14, name="date")
    return pd.DataFrame(
        {
            "risk_score": risk,
            "wet_period_hours": 12.0,
            "wet_period_temp": 22.0,
            "water_balance": balance,
            "precipitation": 0.0,
            "et0": np.abs(balance),
        },
        index=index,
    )


NOW = datetime(2026, 1, 10, 9, 30)
CALM = agro.classify_spray_hours(spray_frame(hours=48))


def test_quiet_conditions_raise_no_alerts():
    assert agro.build_alerts(alert_daily(), CALM, SOY, NOW) == []


def test_alerts_are_sorted_by_severity():
    windy = agro.classify_spray_hours(spray_frame(wind=12, hours=10))
    alerts = agro.build_alerts(alert_daily(risk=90, balance=-5), windy, SOY, NOW)
    assert [alert["severity"] for alert in alerts] == ["critical", "high", "moderate", "moderate"]
    assert alerts[0]["params"]["disease"] == "asian_rust"
    assert {alert["code"] for alert in alerts} == {
        "disease_risk", "water_deficit", "spray_drift", "no_spray_window",
    }  # fmt: skip


def test_disease_alert_ignores_days_beyond_72_hours():
    daily = alert_daily()
    daily.loc["2026-01-14", "risk_score"] = 100
    assert agro.build_alerts(daily, CALM, SOY, NOW) == []
    daily.loc["2026-01-13", "risk_score"] = 80
    assert agro.build_alerts(daily, CALM, SOY, NOW)[0]["code"] == "disease_risk"


def test_water_alert_uses_the_worse_of_observed_and_forecast():
    daily = alert_daily()
    daily.loc["2026-01-10":, "water_balance"] = -5
    alert = agro.build_alerts(daily, CALM, SOY, NOW)[0]
    assert (alert["params"]["period"], alert["params"]["balance"]) == ("forecast", -35.0)
    assert alert["severity"] == "high"

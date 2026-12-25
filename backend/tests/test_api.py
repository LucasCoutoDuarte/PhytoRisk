import io

import httpx
import pandas as pd
import pytest

from tests.conftest import FORECAST_URL, GEOCODING_URL, make_payload

API = "/api/v1"
POINT = {"lat": -12.0, "lon": -55.0}


def test_health(client):
    assert client.get(f"{API}/health").json() == {"status": "ok", "database": True}


def test_risk_payload(client, mock_forecast):
    response = client.get(f"{API}/risk", params=POINT | {"crop": "soybean", "name": "Farm"})
    assert response.status_code == 200
    body = response.json()
    assert (body["crop"], body["disease"], body["is_stale"]) == ("soybean", "asian_rust", False)
    assert body["location"]["name"] == "Farm"
    assert body["data_updated_at"].endswith("+00:00")
    assert len(body["daily"]) == 14
    assert [day["is_forecast"] for day in body["daily"]] == [False] * 7 + [True] * 7
    assert len(body["spray"]) == 48
    # 12 wet hours at 21 deg C, from 19h to 06h, is the soybean optimum.
    assert (body["kpis"]["risk_score"], body["kpis"]["risk_level"]) == (100, "critical")
    assert body["kpis"]["water_balance_7d"] == pytest.approx(-33.6)
    assert body["kpis"]["lwd_24h"] == 12
    assert body["kpis"]["gdd_7d"] == pytest.approx(105)
    assert [alert["code"] for alert in body["alerts"]][:2] == ["disease_risk", "water_deficit"]


def test_risk_depends_on_the_crop_without_a_new_download(client, mock_forecast):
    scores = {
        crop: client.get(f"{API}/risk", params=POINT | {"crop": crop}).json()["kpis"]["risk_score"]
        for crop in ("soybean", "wheat", "coffee")
    }
    assert scores == {"soybean": 100, "wheat": 40, "coffee": 75}
    assert mock_forecast.call_count == 1


def test_risk_falls_back_to_the_last_snapshot(client, open_meteo, expire_cache):
    route = open_meteo.get(FORECAST_URL)
    route.mock(return_value=httpx.Response(200, json=make_payload()))
    fresh = client.get(f"{API}/risk", params=POINT).json()
    expire_cache()
    route.mock(side_effect=httpx.ConnectError("down"))
    response = client.get(f"{API}/risk", params=POINT)
    assert response.status_code == 200
    assert response.json()["is_stale"] is True
    assert response.json()["daily"] == fresh["daily"]


def test_risk_without_snapshot_returns_503(client, open_meteo):
    open_meteo.get(FORECAST_URL).mock(side_effect=httpx.ConnectError("down"))
    response = client.get(f"{API}/risk", params=POINT)
    assert response.status_code == 503
    assert response.json()["detail"] == {"code": "no_snapshot"}


@pytest.mark.parametrize(
    "params",
    [{"lat": 91, "lon": 0}, {"lat": 0, "lon": 181}, {"lat": 0}, POINT | {"crop": "sorghum"}],
)
def test_risk_rejects_invalid_input(client, params):
    assert client.get(f"{API}/risk", params=params).status_code == 422


def test_search(client, open_meteo):
    place = {"id": 1, "name": "Sorriso", "admin1": "Mato Grosso", "country": "Brasil",
             "latitude": -12.5, "longitude": -55.7}  # fmt: skip
    route = open_meteo.get(GEOCODING_URL).mock(
        return_value=httpx.Response(200, json={"results": [place, {**place, "admin1": None}]})
    )
    body = client.get(f"{API}/locations/search", params={"q": "Sorriso", "lang": "es"}).json()
    assert body[0] == {key: value for key, value in place.items() if key != "id"}
    assert route.calls.last.request.url.params["language"] == "es"


def test_search_reports_an_upstream_failure(client, open_meteo):
    open_meteo.get(GEOCODING_URL).mock(return_value=httpx.Response(500))
    response = client.get(f"{API}/locations/search", params={"q": "Sorriso"})
    assert (response.status_code, response.json()["detail"]["code"]) == (
        503, "geocoding_unavailable",
    )  # fmt: skip


def test_presets_gain_risk_after_a_full_sync(client, mock_forecast):
    before = client.get(f"{API}/locations/presets").json()
    assert [preset["risk_level"] for preset in before] == [None] * 3
    runs = client.post(f"{API}/etl/sync").json()
    assert [run["status"] for run in runs] == ["success"] * 3
    after = client.get(f"{API}/locations/presets").json()
    assert [preset["risk_level"] for preset in after] == ["critical", "moderate", "critical"]


def test_sync_forces_a_refresh_of_one_location(client, mock_forecast):
    client.get(f"{API}/risk", params=POINT)
    body = {"latitude": POINT["lat"], "longitude": POINT["lon"]}
    runs = client.post(f"{API}/etl/sync", json=body).json()
    assert (len(runs), runs[0]["trigger"], mock_forecast.call_count) == (1, "manual", 2)


def test_etl_status_tracks_pipeline_health(client, open_meteo):
    def health() -> tuple:
        status = client.get(f"{API}/etl/status").json()
        return status["health"], status["runs_24h"], status["success_rate_24h"]

    body = {"latitude": 1, "longitude": 1}
    route = open_meteo.get(FORECAST_URL).mock(return_value=httpx.Response(400))
    assert health() == ("idle", 0, None)
    failed = client.post(f"{API}/etl/sync", json=body)
    assert (failed.status_code, failed.json()[0]["status"]) == (200, "failed")
    assert health() == ("down", 1, 0.0)
    route.mock(return_value=httpx.Response(200, json=make_payload()))
    client.post(f"{API}/etl/sync", json=body)
    assert health() == ("healthy", 2, 0.5)
    route.mock(return_value=httpx.Response(400))
    client.post(f"{API}/etl/sync", json=body)
    assert health() == ("degraded", 3, 0.333)


def test_export_csv(client, mock_forecast):
    client.get(f"{API}/risk", params=POINT | {"name": "São João"})
    response = client.get(f"{API}/export", params=POINT | {"crop": "coffee", "format": "csv"})
    assert response.headers["content-type"].startswith("text/csv")
    assert "phytorisk_sao-joao_coffee_" in response.headers["content-disposition"]
    frame = pd.read_csv(io.StringIO(response.text))
    assert len(frame) == 14
    assert {"date", "risk_score", "water_balance_cum", "gdd_cum", "lwd_hours"} <= set(frame)


def test_export_json_matches_the_dashboard(client, mock_forecast):
    exported = client.get(f"{API}/export", params=POINT | {"format": "json"}).json()
    dashboard = client.get(f"{API}/risk", params=POINT).json()["daily"]
    assert [row["date"] for row in exported] == [row["date"] for row in dashboard]
    assert [row["risk_score"] for row in exported] == [row["risk_score"] for row in dashboard]

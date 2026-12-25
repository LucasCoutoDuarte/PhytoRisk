from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.concurrency import run_in_threadpool

from app.etl import loader, pipeline
from app.routes.dependencies import Latitude, Longitude, SessionDep, service_unavailable
from app.schemas import Crop, RiskResponse
from app.services.risk_service import SnapshotUnavailable, build_dashboard

router = APIRouter(prefix="/risk", tags=["risk"])
Label = Annotated[str | None, Query(max_length=120)]


@router.get("", response_model=RiskResponse)
async def get_risk(
    session: SessionDep,
    lat: Latitude,
    lon: Longitude,
    crop: Crop = "soybean",
    name: Label = None,
    admin1: Label = None,
    country: Label = None,
):
    """Dashboard payload. Falls back to the last snapshot when Open-Meteo is unavailable."""
    location = loader.get_or_create_location(session, lat, lon, name, admin1, country)
    refreshed = await pipeline.ensure_fresh(location)
    session.refresh(location)  # the pipeline wrote the UTC offset in its own session
    try:
        return await run_in_threadpool(
            build_dashboard, session, location, crop, is_stale=not refreshed
        )
    except SnapshotUnavailable as exc:
        raise service_unavailable("no_snapshot") from exc

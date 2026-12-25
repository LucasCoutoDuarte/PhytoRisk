from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.core.database import Location
from app.etl.extractor import ExtractionError, search_places
from app.routes.dependencies import SessionDep, service_unavailable
from app.schemas import PlaceOut, PresetOut
from app.services.agronomy_models import risk_level
from app.services.presets import PRESETS
from app.services.risk_service import SnapshotUnavailable, build_crop_series

router = APIRouter(prefix="/locations", tags=["locations"])


@router.get("/search", response_model=list[PlaceOut])
async def search(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    lang: Literal["pt", "en", "es"] = "pt",
):
    try:
        return await search_places(q, lang)
    except ExtractionError as exc:
        raise service_unavailable("geocoding_unavailable") from exc


@router.get("/presets", response_model=list[PresetOut])
def presets(session: SessionDep):
    """Presets with today's risk, read from SQLite only."""
    result = []
    for preset in PRESETS:
        location = session.scalar(select(Location).where(Location.preset_id == preset.id))
        score = None
        if location is not None:
            try:
                daily = build_crop_series(session, location, preset.crop).daily
                score = float(daily.loc[daily["is_forecast"], "risk_score"].iloc[0])
            except SnapshotUnavailable:
                pass
        result.append(
            asdict(preset)
            | {
                "risk_score": None if score is None else round(score, 1),
                "risk_level": None if score is None else risk_level(score),
            }
        )
    return result

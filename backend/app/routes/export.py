import re
import unicodedata
from typing import Literal

import pandas as pd
from fastapi import APIRouter, Response
from fastapi.concurrency import run_in_threadpool

from app.etl import loader, pipeline
from app.routes.dependencies import Latitude, Longitude, SessionDep, service_unavailable
from app.schemas import Crop
from app.services.risk_service import SnapshotUnavailable, build_crop_series, daily_records

router = APIRouter(prefix="/export", tags=["export"])


def _slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


@router.get("")
async def export(
    session: SessionDep,
    lat: Latitude,
    lon: Longitude,
    crop: Crop = "soybean",
    format: Literal["csv", "json"] = "csv",
):
    """Processed daily series, with every computed index, as a file download."""
    location = loader.get_or_create_location(session, lat, lon)
    await pipeline.ensure_fresh(location)
    session.refresh(location)
    try:
        series = await run_in_threadpool(build_crop_series, session, location, crop)
    except SnapshotUnavailable as exc:
        raise service_unavailable("no_snapshot") from exc

    frame = pd.DataFrame(daily_records(series))
    place = _slug(location.name or "") or f"{location.latitude}_{location.longitude}"
    filename = f"phytorisk_{place}_{crop}_{series.now:%Y%m%d}.{format}"
    if format == "csv":
        content, media_type = frame.to_csv(index=False), "text/csv"
    else:
        content = frame.astype({"date": str}).to_json(orient="records")
        media_type = "application/json"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

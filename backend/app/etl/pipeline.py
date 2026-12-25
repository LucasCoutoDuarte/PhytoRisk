"""Orchestrates Extract -> Transform -> Load for one location and logs every run."""

import asyncio
import logging
import time
from collections import defaultdict

from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.database import EtlRun, Location, SessionLocal, utcnow
from app.etl import extractor, loader
from app.etl.transformer import transform

logger = logging.getLogger(__name__)

# One lock per location, so concurrent requests do not download the same series twice.
_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


def _transform_and_load(payload: dict, run: EtlRun) -> None:
    result = transform(payload)
    with SessionLocal() as session:
        location = session.get_one(Location, run.location_id)
        run.rows_processed = loader.load_series(session, location, payload, result)
        run.values_imputed = result.values_imputed
        run.rows_dropped = result.rows_dropped
        session.commit()


def _save_run(run: EtlRun) -> None:
    with SessionLocal() as session:
        session.add(run)
        session.commit()


async def run_etl(location: Location, trigger: str) -> EtlRun:
    """Run the pipeline. Failures are logged and returned, never raised."""
    started = time.perf_counter()
    run = EtlRun(
        location_id=location.id,
        trigger=trigger,
        status="success",
        started_at=utcnow(),
        rows_processed=0,
        values_imputed=0,
        rows_dropped=0,
    )
    try:
        payload = await extractor.fetch_forecast(location.latitude, location.longitude)
        await run_in_threadpool(_transform_and_load, payload, run)
    except Exception as exc:  # a failed run must fall back to the last snapshot
        logger.exception("ETL failed for location %s", location.id)
        run.status = "failed"
        run.rows_processed = 0
        run.error = f"{type(exc).__name__}: {exc}"[:500]
    run.finished_at = utcnow()
    run.latency_ms = round((time.perf_counter() - started) * 1000)
    await run_in_threadpool(_save_run, run)
    return run


async def ensure_fresh(location: Location) -> bool:
    """Refresh an expired snapshot. Returns False when the refresh was needed but failed."""
    ttl = get_settings().cache_ttl_minutes

    def fresh() -> bool:
        with SessionLocal() as session:
            return loader.is_fresh(loader.last_successful_run(session, location.id), ttl)

    if fresh():
        return True
    async with _locks[location.id]:
        if fresh():  # another request refreshed it while this one waited
            return True
        return (await run_etl(location, trigger="on_demand")).status == "success"


async def sync_locations(locations: list[Location], trigger: str) -> list[EtlRun]:
    """Refresh sequentially, to stay gentle with the public API."""
    runs = []
    for location in locations:
        async with _locks[location.id]:
            runs.append(await run_etl(location, trigger))
    return runs

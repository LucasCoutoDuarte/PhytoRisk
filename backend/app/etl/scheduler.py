"""Periodic ETL job, configured through environment variables."""

import logging
from datetime import UTC, datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import Settings, get_settings
from app.core.database import SessionLocal
from app.etl import loader, pipeline

logger = logging.getLogger(__name__)
JOB_ID = "refresh_tracked_locations"


async def refresh_tracked_locations() -> None:
    with SessionLocal() as session:
        locations = loader.tracked_locations(session, get_settings().etl_max_tracked_locations)
    runs = await pipeline.sync_locations(locations, trigger="scheduled")
    succeeded = sum(run.status == "success" for run in runs)
    logger.info("Scheduled ETL finished: %d/%d locations refreshed", succeeded, len(runs))


def create_scheduler(settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=UTC)
    scheduler.add_job(
        refresh_tracked_locations,
        trigger="interval",
        minutes=settings.etl_interval_minutes,
        id=JOB_ID,
        next_run_time=datetime.now(UTC),  # warm the presets as soon as the API starts
        max_instances=1,
        coalesce=True,
    )
    return scheduler

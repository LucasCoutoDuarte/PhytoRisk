from datetime import timedelta

from fastapi import APIRouter, Request
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.database import EtlRun, utcnow
from app.etl import loader, pipeline
from app.etl.scheduler import JOB_ID
from app.routes.dependencies import SessionDep
from app.schemas import EtlRunOut, EtlStatus, SyncRequest

router = APIRouter(prefix="/etl", tags=["etl"])
RECENT_RUNS = 10


@router.post("/sync", response_model=list[EtlRunOut])
async def sync(session: SessionDep, body: SyncRequest | None = None):
    """Force a refresh of one location or, without a body, of every tracked location.

    Failed runs are reported through `status` and `error`; the last snapshot is untouched.
    """
    if body is None:
        limit = get_settings().etl_max_tracked_locations
        locations = loader.tracked_locations(session, limit)
    else:
        locations = [loader.get_or_create_location(session, body.latitude, body.longitude)]
    return await pipeline.sync_locations(locations, trigger="manual")


@router.get("/status", response_model=EtlStatus)
def status(session: SessionDep, request: Request):
    settings = get_settings()
    recent = list(session.scalars(select(EtlRun).order_by(EtlRun.id.desc()).limit(RECENT_RUNS)))
    outcomes = dict(
        session.execute(
            select(EtlRun.status, func.count())
            .where(EtlRun.started_at >= utcnow() - timedelta(hours=24))
            .group_by(EtlRun.status)
        ).all()
    )
    total = sum(outcomes.values())
    rate = outcomes.get("success", 0) / total if total else None

    if not recent:
        health = "idle"
    elif recent[0].status == "success":
        health = "healthy"
    else:
        health = "degraded" if any(run.status == "success" for run in recent) else "down"

    scheduler = getattr(request.app.state, "scheduler", None)
    job = scheduler.get_job(JOB_ID) if scheduler else None
    return EtlStatus(
        health=health,
        last_run=recent[0] if recent else None,
        last_success_at=session.scalar(
            select(func.max(EtlRun.finished_at)).where(EtlRun.status == "success")
        ),
        runs_24h=total,
        success_rate_24h=None if rate is None else round(rate, 3),
        scheduler_enabled=job is not None,
        interval_minutes=settings.etl_interval_minutes,
        next_run_at=job.next_run_time if job else None,
        recent_runs=recent,
    )

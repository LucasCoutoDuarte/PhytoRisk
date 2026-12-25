import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.etl.loader import seed_presets
from app.etl.scheduler import create_scheduler
from app.routes import etl, export, health, locations, risk

settings = get_settings()
logging.basicConfig(
    level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    init_db()
    with SessionLocal() as session:
        seed_presets(session)
    app.state.scheduler = None
    if settings.etl_scheduler_enabled:
        app.state.scheduler = create_scheduler(settings)
        app.state.scheduler.start()
    yield
    if app.state.scheduler:
        app.state.scheduler.shutdown(wait=False)


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Phytosanitary and climate risk monitor built on public Open-Meteo data.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
for module in (health, locations, risk, etl, export):
    app.include_router(module.router, prefix=settings.api_prefix)

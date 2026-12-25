from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.routes.dependencies import SessionDep
from app.schemas import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health)
def health(session: SessionDep):
    try:
        session.execute(text("SELECT 1"))
        return Health(status="ok", database=True)
    except SQLAlchemyError:
        return Health(status="degraded", database=False)

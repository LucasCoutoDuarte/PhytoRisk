from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_session

SessionDep = Annotated[Session, Depends(get_session)]
Latitude = Annotated[float, Query(ge=-90, le=90)]
Longitude = Annotated[float, Query(ge=-180, le=180)]


def service_unavailable(code: str) -> HTTPException:
    """503 with a machine-readable code; the frontend owns the translated message."""
    return HTTPException(status_code=503, detail={"code": code})

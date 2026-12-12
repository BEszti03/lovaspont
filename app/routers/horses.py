from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import Horse
from app.schemas import ErrorResponse, HorseOut
from app.service import InvalidBooking, available_horses

router = APIRouter(tags=["horses"])


@router.get("/horses", response_model=list[HorseOut])
def list_horses(db: Session = Depends(get_db)) -> list[HorseOut]:
    rows = db.execute(select(Horse).order_by(Horse.name)).scalars().all()
    return [HorseOut.model_validate(row) for row in rows]


@router.get(
    "/horses/available",
    response_model=list[HorseOut],
    responses={422: {"model": ErrorResponse}},
)
def list_available_horses(
    start: datetime = Query(..., description="Időszak kezdete (ISO-8601)"),
    end: datetime = Query(..., description="Időszak vége (ISO-8601)"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[HorseOut]:
    def aware(value: datetime) -> datetime:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value

    try:
        horses = available_horses(db, aware(start), aware(end), settings)
    except InvalidBooking as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_time_range", "message": str(exc)},
        ) from exc
    return [HorseOut.model_validate(horse) for horse in horses]

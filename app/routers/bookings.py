from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.schemas import BookingCreate, BookingOut, ErrorResponse
from app.service import (
    BookingRejected,
    InvalidBooking,
    create_booking,
    delete_booking,
    list_bookings,
    to_out,
)

router = APIRouter(tags=["bookings"])


@router.post(
    "/bookings",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingOut,
    responses={
        409: {"model": ErrorResponse, "description": "Ütközés vagy üzleti szabálysértés"},
        422: {"model": ErrorResponse, "description": "Érvénytelen adat"},
    },
)
def create(
    payload: BookingCreate,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BookingOut:
    if settings.enable_fault_injection and request.headers.get("x-fault-inject") == "500":
        raise HTTPException(
            status_code=500,
            detail={
                "code": "injected_fault",
                "message": "Szándékos hiba SLO-riasztás teszteléséhez.",
            },
        )
    try:
        booking = create_booking(db, payload, settings)
    except InvalidBooking as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_booking", "message": str(exc)},
        ) from exc
    except BookingRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": exc.violations[0].code,
                "message": "; ".join(v.message for v in exc.violations),
                "violations": [{"code": v.code, "message": v.message} for v in exc.violations],
            },
        ) from exc
    return to_out(booking)


@router.get("/bookings", response_model=list[BookingOut])
def list_all(db: Session = Depends(get_db)) -> list[BookingOut]:
    return [to_out(booking) for booking in list_bookings(db)]


@router.delete(
    "/bookings/{booking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorResponse}},
)
def delete(booking_id: int, db: Session = Depends(get_db)) -> Response:
    if not delete_booking(db, booking_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "not_found", "message": f"Nincs ilyen foglalás: {booking_id}."},
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)

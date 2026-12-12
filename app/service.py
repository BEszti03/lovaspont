"""Foglalási üzleti logika: tranzakció, zárolás, szabályellenőrzés."""

from collections import defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import metrics
from app.config import Settings
from app.models import Booking, Horse, Instructor
from app.rules import (
    Interval,
    Violation,
    booked_hours_on_day,
    day_bounds,
    gap_conflict,
    overlaps,
    validate_booking,
)
from app.schemas import BookingCreate, BookingOut

UTC = UTC


class InvalidBooking(Exception):
    """Érvénytelen kérés (422)."""


class BookingRejected(Exception):
    """Üzleti szabályba ütköző kérés (409)."""

    def __init__(self, violations: list[Violation]) -> None:
        self.violations = violations
        super().__init__("; ".join(v.message for v in violations))


def _validate_interval(start: datetime, end: datetime, settings: Settings) -> Interval:
    try:
        interval = Interval(start, end)
    except ValueError as exc:
        raise InvalidBooking("A foglalás végének később kell lennie a kezdésnél.") from exc

    if interval.start.date() != interval.end.date():
        raise InvalidBooking("Egy foglalásnak ugyanarra az UTC-napra kell esnie.")
    if interval.end - interval.start > timedelta(hours=settings.max_booking_hours):
        raise InvalidBooking(
            f"Egy foglalás legfeljebb {settings.max_booking_hours:g} óra hosszú lehet."
        )
    return interval


def _window(interval: Interval, settings: Settings) -> tuple[datetime, datetime]:
    gap = timedelta(minutes=settings.min_gap_minutes)
    day_start, day_end = day_bounds(interval.start.date())
    start = min(day_start, interval.start - gap)
    end = max(day_end, interval.end + gap)
    return start, end


def to_out(booking: Booking) -> BookingOut:
    return BookingOut(
        id=booking.id,
        horse_id=booking.horse_id,
        horse_name=booking.horse.name,
        instructor_id=booking.instructor_id,
        instructor_name=booking.instructor.name,
        rider_name=booking.rider_name,
        start_time=booking.start_time,
        end_time=booking.end_time,
        created_at=booking.created_at,
    )


def create_booking(session: Session, data: BookingCreate, settings: Settings) -> Booking:
    interval = _validate_interval(data.start_time, data.end_time, settings)
    window_start, window_end = _window(interval, settings)

    try:
        # A ló, majd az oktató sorának zárolása szerializálja az azonos
        # erőforrásra érkező párhuzamos foglalásokat. Minden tranzakció
        # ugyanabban a sorrendben zár, ezért nem alakul ki holtpont.
        horse = session.execute(
            select(Horse).where(Horse.id == data.horse_id).with_for_update()
        ).scalar_one_or_none()
        if horse is None or not horse.active:
            raise InvalidBooking(f"Ismeretlen vagy inaktív ló: {data.horse_id}.")

        instructor = session.execute(
            select(Instructor).where(Instructor.id == data.instructor_id).with_for_update()
        ).scalar_one_or_none()
        if instructor is None or not instructor.active:
            raise InvalidBooking(f"Ismeretlen vagy inaktív oktató: {data.instructor_id}.")

        horse_rows = (
            session.execute(
                select(Booking).where(
                    Booking.horse_id == horse.id,
                    Booking.start_time < window_end,
                    Booking.end_time > window_start,
                )
            )
            .scalars()
            .all()
        )
        instructor_rows = (
            session.execute(
                select(Booking).where(
                    Booking.instructor_id == instructor.id,
                    Booking.start_time < window_end,
                    Booking.end_time > window_start,
                )
            )
            .scalars()
            .all()
        )

        violations = validate_booking(
            interval,
            [Interval(b.start_time, b.end_time) for b in horse_rows],
            [Interval(b.start_time, b.end_time) for b in instructor_rows],
            max_daily_hours=settings.max_daily_hours,
            min_gap_minutes=settings.min_gap_minutes,
        )
        if violations:
            for violation in violations:
                metrics.BOOKINGS_REJECTED.labels(reason=violation.code).inc()
            raise BookingRejected(violations)

        booking = Booking(
            horse=horse,
            instructor=instructor,
            horse_id=horse.id,
            instructor_id=instructor.id,
            rider_name=data.rider_name.strip(),
            start_time=interval.start,
            end_time=interval.end,
        )
        session.add(booking)
        session.commit()
        session.refresh(booking)
        metrics.BOOKINGS_CREATED.inc()
        return booking
    except Exception:
        session.rollback()
        raise


def list_bookings(session: Session) -> list[Booking]:
    return list(
        session.execute(select(Booking).order_by(Booking.start_time, Booking.id)).scalars().all()
    )


def delete_booking(session: Session, booking_id: int) -> bool:
    booking = session.get(Booking, booking_id)
    if booking is None:
        return False
    session.delete(booking)
    session.commit()
    return True


def available_horses(
    session: Session, start: datetime, end: datetime, settings: Settings
) -> list[Horse]:
    """Szabad lovak egy tetszőleges időszakra.

    Az ütközés és a szünet minden hosszúságú intervallumra érvényes. A napi
    óralimit csak akkor vizsgáljuk, ha a kért időszak ugyanarra az UTC-napra
    esik és legfeljebb egy foglalás hosszú, mert egy többnapos
    rendelkezésre-állás lekérdezésnél a napi limit nem értelmezhető
    foglalásként.
    """
    try:
        interval = Interval(start, end)
    except ValueError as exc:
        raise InvalidBooking("A foglalás végének később kell lennie a kezdésnél.") from exc

    window_start, window_end = _window(interval, settings)
    metrics.AVAILABILITY_REQUESTS.inc()

    horses = list(
        session.execute(select(Horse).where(Horse.active.is_(True)).order_by(Horse.name))
        .scalars()
        .all()
    )
    rows = (
        session.execute(
            select(Booking).where(
                Booking.start_time < window_end,
                Booking.end_time > window_start,
            )
        )
        .scalars()
        .all()
    )
    by_horse: dict[int, list[Booking]] = defaultdict(list)
    for row in rows:
        by_horse[row.horse_id].append(row)

    same_day = interval.start.date() == interval.end.date()
    duration_hours = (interval.end - interval.start).total_seconds() / 3600.0
    check_daily_limit = same_day and duration_hours <= settings.max_booking_hours

    result: list[Horse] = []
    for horse in horses:
        intervals = [Interval(b.start_time, b.end_time) for b in by_horse[horse.id]]
        if any(overlaps(interval, existing) for existing in intervals):
            continue
        if any(
            gap_conflict(interval, existing, settings.min_gap_minutes) for existing in intervals
        ):
            continue
        if check_daily_limit:
            already = booked_hours_on_day(intervals, interval.start.date())
            if already + duration_hours > settings.max_daily_hours + 1e-9:
                continue
        result.append(horse)
    return result

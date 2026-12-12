"""Tiszta, adatbázistól független üzleti szabályok.

A szabályok külön modulban élnek, hogy unit teszttel is bizonyíthatók legyenek,
ne csak egy adatbázisos integrációs teszttel.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

UTC = UTC


@dataclass(frozen=True)
class Interval:
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if self.start.tzinfo is None:
            object.__setattr__(self, "start", self.start.replace(tzinfo=UTC))
        if self.end.tzinfo is None:
            object.__setattr__(self, "end", self.end.replace(tzinfo=UTC))
        if self.end <= self.start:
            raise ValueError("Az intervallumnak pozitív hosszúnak kell lennie.")


@dataclass(frozen=True)
class Violation:
    code: str
    message: str


def overlaps(a: Interval, b: Interval) -> bool:
    return a.start < b.end and a.end > b.start


def gap_conflict(a: Interval, b: Interval, min_gap_minutes: int) -> bool:
    """Igaz, ha a két foglalás között kevesebb, mint a megadott szünet van.

    Az érintkezés (0 perc szünet) és az átfedés is szabálysértés. Pontosan
    `min_gap_minutes` szünet megengedett.
    """
    gap = timedelta(minutes=min_gap_minutes)
    return a.start < b.end + gap and a.end > b.start - gap


def day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=UTC)
    return start, start + timedelta(days=1)


def booked_hours_on_day(intervals: list[Interval], day: date) -> float:
    """A napra eső foglalások összhossza órában (UTC naphatár)."""
    day_start, day_end = day_bounds(day)
    seconds = 0.0
    for interval in intervals:
        start = max(interval.start, day_start)
        end = min(interval.end, day_end)
        if end > start:
            seconds += (end - start).total_seconds()
    return seconds / 3600.0


def validate_booking(
    candidate: Interval,
    horse_bookings: list[Interval],
    instructor_bookings: list[Interval],
    *,
    max_daily_hours: float,
    min_gap_minutes: int,
) -> list[Violation]:
    """Visszaadja a jelölt foglalás összes szabálysértését."""
    violations: list[Violation] = []

    for existing in horse_bookings:
        if overlaps(candidate, existing):
            violations.append(Violation("horse_overlap", "A ló ebben az időszakban már foglalt."))
            break
        if gap_conflict(candidate, existing, min_gap_minutes):
            violations.append(
                Violation(
                    "horse_gap",
                    f"A ló következő foglalása előtt legalább {min_gap_minutes} perc szünet kell.",
                )
            )
            break

    for existing in instructor_bookings:
        if overlaps(candidate, existing):
            violations.append(
                Violation("instructor_overlap", "Az oktató ebben az időszakban már foglalt.")
            )
            break

    day = candidate.start.astimezone(UTC).date()
    candidate_hours = (candidate.end - candidate.start).total_seconds() / 3600.0
    already = booked_hours_on_day(horse_bookings, day)
    if already + candidate_hours > max_daily_hours + 1e-9:
        violations.append(
            Violation(
                "daily_limit",
                (
                    f"A ló napi limitje {max_daily_hours:g} óra; ezen a napon már "
                    f"{already:g} óra le van foglalva."
                ),
            )
        )

    return violations

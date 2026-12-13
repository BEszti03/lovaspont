from datetime import UTC, datetime

import pytest

from app.rules import (
    Interval,
    booked_hours_on_day,
    gap_conflict,
    overlaps,
    validate_booking,
)


def dt(day: int, clock: str) -> datetime:
    hour, minute = (int(part) for part in clock.split(":"))
    return datetime(2027, 5, day, hour, minute, tzinfo=UTC)


def interval(day: int, start: str, end: str) -> Interval:
    return Interval(dt(day, start), dt(day, end))


def test_overlap_detection() -> None:
    assert overlaps(interval(1, "10:00", "11:00"), interval(1, "10:00", "11:00"))
    assert overlaps(interval(1, "10:00", "11:00"), interval(1, "10:30", "11:30"))
    assert not overlaps(interval(1, "10:00", "11:00"), interval(1, "11:00", "12:00"))
    assert not overlaps(interval(1, "11:00", "12:00"), interval(1, "10:00", "11:00"))


def test_gap_rule_exact_boundary_is_allowed() -> None:
    existing = interval(1, "10:00", "11:00")
    candidate = interval(1, "11:30", "12:30")
    assert gap_conflict(candidate, existing, 30)  # szándékos piros futás


def test_gap_rule_one_minute_short_is_rejected() -> None:
    existing = interval(1, "10:00", "11:00")
    candidate = interval(1, "11:29", "12:29")
    assert gap_conflict(candidate, existing, 30)


def test_daily_hours_are_summed() -> None:
    intervals = [
        interval(1, "10:00", "11:00"),
        interval(1, "12:00", "13:00"),
        interval(1, "14:00", "15:00"),
    ]
    assert booked_hours_on_day(intervals, dt(1, "00:00").date()) == 3.0


def test_daily_limit_violation() -> None:
    existing = [interval(1, "08:00", "10:00"), interval(1, "10:30", "12:30")]
    candidate = interval(1, "13:00", "15:00")
    violations = validate_booking(
        candidate,
        existing,
        [],
        max_daily_hours=4,
        min_gap_minutes=30,
    )
    assert any(v.code == "daily_limit" for v in violations)


def test_instructor_overlap_is_reported() -> None:
    violations = validate_booking(
        interval(1, "10:00", "11:00"),
        [interval(1, "08:00", "09:00")],
        [interval(1, "10:30", "11:30")],
        max_daily_hours=4,
        min_gap_minutes=30,
    )
    assert [v.code for v in violations] == ["instructor_overlap"]


def test_naive_datetime_is_normalized_to_utc() -> None:
    naive = Interval(datetime(2027, 5, 1, 10), datetime(2027, 5, 1, 11))
    assert naive.start.tzinfo == UTC
    assert naive.end.tzinfo == UTC


def test_invalid_interval_raises() -> None:
    with pytest.raises(ValueError):
        Interval(dt(1, "11:00"), dt(1, "10:00"))

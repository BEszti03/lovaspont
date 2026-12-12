from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

from app.config import get_settings
from app.db import SessionLocal
from app.schemas import BookingCreate
from app.service import BookingRejected, create_booking


def test_health_reports_database_ok(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_reference_data_is_listed(client) -> None:
    horses = client.get("/horses")
    instructors = client.get("/instructors")
    assert horses.status_code == 200
    assert instructors.status_code == 200
    assert {row["name"] for row in horses.json()} >= {"Bolygó", "Csillag", "Villám"}
    assert len(instructors.json()) == 3


def test_available_horses_excludes_booked_horse(client) -> None:
    start = datetime(2027, 6, 1, 9, 0, tzinfo=UTC)
    end = start + timedelta(hours=1)
    horses = client.get("/horses").json()
    instructors = client.get("/instructors").json()

    created = client.post(
        "/bookings",
        json={
            "horse_id": horses[0]["id"],
            "instructor_id": instructors[0]["id"],
            "rider_name": "Teszt Lovas",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        },
    )
    assert created.status_code == 201, created.text

    available = client.get(
        "/horses/available",
        params={"start": start.isoformat(), "end": end.isoformat()},
    )
    assert available.status_code == 200
    assert horses[0]["id"] not in {row["id"] for row in available.json()}
    assert horses[1]["id"] in {row["id"] for row in available.json()}


def test_availability_accepts_multi_day_range(client) -> None:
    start = datetime(2027, 7, 1, 0, 0, tzinfo=UTC)
    end = datetime(2027, 7, 3, 0, 0, tzinfo=UTC)
    response = client.get(
        "/horses/available",
        params={"start": start.isoformat(), "end": end.isoformat()},
    )
    assert response.status_code == 200, response.text
    assert len(response.json()) == 3


def test_booking_is_created_listed_and_duplicate_is_rejected(client) -> None:
    start = datetime(2027, 6, 2, 9, 0, tzinfo=UTC)
    end = start + timedelta(hours=1)
    payload = {
        "horse_id": 1,
        "instructor_id": 1,
        "rider_name": "Kis Anna",
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
    }

    first = client.post("/bookings", json=payload)
    assert first.status_code == 201, first.text
    booking_id = first.json()["id"]

    listed = client.get("/bookings")
    assert listed.status_code == 200
    assert any(row["id"] == booking_id for row in listed.json())

    duplicate = client.post("/bookings", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "horse_overlap"

    deleted = client.delete(f"/bookings/{booking_id}")
    assert deleted.status_code == 204
    assert client.delete(f"/bookings/{booking_id}").status_code == 404


def test_instructor_cannot_be_double_booked(client) -> None:
    start = datetime(2027, 6, 3, 10, 0, tzinfo=UTC)
    end = start + timedelta(hours=1)
    payload = {
        "horse_id": 1,
        "instructor_id": 1,
        "rider_name": "Első Lovas",
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
    }
    assert client.post("/bookings", json=payload).status_code == 201

    other_horse = {**payload, "horse_id": 2, "rider_name": "Második Lovas"}
    response = client.post("/bookings", json=other_horse)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "instructor_overlap"


def test_minimum_gap_rule(client) -> None:
    day = datetime(2027, 6, 4, 10, 0, tzinfo=UTC)
    first = {
        "horse_id": 1,
        "instructor_id": 1,
        "rider_name": "Első",
        "start_time": day.isoformat(),
        "end_time": (day + timedelta(hours=1)).isoformat(),
    }
    assert client.post("/bookings", json=first).status_code == 201

    too_close = {
        **first,
        "instructor_id": 2,
        "rider_name": "Második",
        "start_time": (day + timedelta(hours=1, minutes=29)).isoformat(),
        "end_time": (day + timedelta(hours=2, minutes=29)).isoformat(),
    }
    response = client.post("/bookings", json=too_close)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "horse_gap"

    exact_gap = {
        **too_close,
        "rider_name": "Harmadik",
        "start_time": (day + timedelta(hours=1, minutes=30)).isoformat(),
        "end_time": (day + timedelta(hours=2, minutes=30)).isoformat(),
    }
    assert client.post("/bookings", json=exact_gap).status_code == 201


def test_daily_hour_limit_is_configurable_and_enforced(client) -> None:
    day = datetime(2027, 6, 5, 8, 0, tzinfo=UTC)
    for index in range(4):
        start = day + timedelta(hours=index * 1.5)
        payload = {
            "horse_id": 1,
            "instructor_id": (index % 3) + 1,
            "rider_name": f"Lovas {index}",
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(hours=1)).isoformat(),
        }
        assert client.post("/bookings", json=payload).status_code == 201, payload

    extra_start = day + timedelta(hours=6)
    extra = {
        "horse_id": 1,
        "instructor_id": 1,
        "rider_name": "Ötödik Lovas",
        "start_time": extra_start.isoformat(),
        "end_time": (extra_start + timedelta(hours=1)).isoformat(),
    }
    response = client.post("/bookings", json=extra)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "daily_limit"


def test_invalid_requests_return_422(client) -> None:
    start = datetime(2027, 6, 6, 10, 0, tzinfo=UTC)
    base = {
        "horse_id": 1,
        "instructor_id": 1,
        "rider_name": "Teszt",
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(hours=1)).isoformat(),
    }
    assert client.post("/bookings", json={**base, "end_time": start.isoformat()}).status_code == 422
    assert client.post("/bookings", json={**base, "horse_id": 9999}).status_code == 422
    assert (
        client.post(
            "/bookings",
            json={
                **base,
                "end_time": (start + timedelta(hours=5)).isoformat(),
            },
        ).status_code
        == 422
    )


def test_concurrent_requests_create_exactly_one_booking() -> None:
    """Két párhuzamos kérés közül pontosan egy foglalás születhet."""
    start = datetime(2027, 6, 7, 10, 0, tzinfo=UTC)
    payload = BookingCreate(
        horse_id=1,
        instructor_id=1,
        rider_name="Párhuzamos Lovas",
        start_time=start,
        end_time=start + timedelta(hours=1),
    )
    barrier = Barrier(2)
    settings = get_settings()

    def worker() -> str:
        with SessionLocal() as session:
            barrier.wait()
            try:
                create_booking(session, payload, settings)
                return "created"
            except BookingRejected:
                return "rejected"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: worker(), range(2)))

    assert sorted(results) == ["created", "rejected"]

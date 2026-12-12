"""A feladat 4. pontjában előírt, valódi HTTP-n futó felhasználói út."""

import os
import random
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest

pytestmark = pytest.mark.e2e

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


def test_rider_books_a_lesson_and_duplicate_is_rejected() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        health = client.get("/health")
        assert health.status_code == 200, health.text
        assert health.json()["database"] == "ok"

        horses = client.get("/horses").json()
        instructors = client.get("/instructors").json()
        assert horses and instructors

        # Egyedi, távoli időpont, hogy ismételt futás se ütközhessen.
        base_day = datetime.now(UTC).date() + timedelta(days=random.randint(120, 300))
        start = datetime(base_day.year, base_day.month, base_day.day, 3, 0, tzinfo=UTC)
        end = start + timedelta(hours=1)

        available = client.get(
            "/horses/available",
            params={"start": start.isoformat(), "end": end.isoformat()},
        )
        assert available.status_code == 200, available.text
        horse = available.json()[0]

        payload = {
            "horse_id": horse["id"],
            "instructor_id": instructors[0]["id"],
            "rider_name": f"E2E Lovas {uuid.uuid4().hex[:8]}",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
        }

        created = client.post("/bookings", json=payload)
        assert created.status_code == 201, created.text
        booking_id = created.json()["id"]

        listed = client.get("/bookings")
        assert listed.status_code == 200
        assert any(row["id"] == booking_id for row in listed.json())

        duplicate = client.post("/bookings", json=payload)
        assert duplicate.status_code == 409, duplicate.text
        assert duplicate.json()["detail"]["code"] in {"horse_overlap", "instructor_overlap"}

        assert client.delete(f"/bookings/{booking_id}").status_code == 204

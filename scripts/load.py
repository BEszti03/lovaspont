#!/usr/bin/env python3
"""Reprodukálható terhelés a dashboard és a riasztások bizonyításához."""

from __future__ import annotations

import os
import random
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
WORKERS = int(os.getenv("LOAD_WORKERS", "8"))
DAYS = int(os.getenv("LOAD_DAYS", "10"))


def main() -> int:
    counters: Counter[str] = Counter()
    lock = threading.Lock()

    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        horses = client.get("/horses").json()
        instructors = client.get("/instructors").json()
        if not horses or not instructors:
            print("Nincs törzsadat.", file=sys.stderr)
            return 1

        start_day = datetime.now(UTC).date() + timedelta(days=45)
        jobs: list[dict] = []
        for day_offset in range(DAYS):
            day = start_day + timedelta(days=day_offset)
            for slot in range(4):
                hour = 6 + slot * 2
                minute = 30 if slot % 2 else 0
                for index, horse in enumerate(horses):
                    start = datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)
                    jobs.append(
                        {
                            "horse_id": horse["id"],
                            "instructor_id": instructors[index % len(instructors)]["id"],
                            "rider_name": f"Terhelés {day_offset}-{slot}-{index}",
                            "start_time": start.isoformat(),
                            "end_time": (start + timedelta(hours=1)).isoformat(),
                        }
                    )

        # Néhány szándékos duplikátum 409-et generál (ez nem 5xx, ezért az SLO-t nem rontja).
        duplicates = random.sample(jobs, k=max(1, len(jobs) // 20))
        jobs.extend(duplicates)

        def send(payload: dict) -> None:
            response = client.post("/bookings", json=payload)
            key = f"POST /bookings {response.status_code}"
            with lock:
                counters[key] += 1

        def read() -> None:
            response = client.get("/horses")
            with lock:
                counters[f"GET /horses {response.status_code}"] += 1
            response = client.get("/bookings")
            with lock:
                counters[f"GET /bookings {response.status_code}"] += 1

        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(send, jobs))
            list(pool.map(lambda _: read(), range(80)))

        # Szándékos 5xx: riasztás- és rollback-teszt. Csak staging/dev környezetben engedélyezett.
        faults = 0
        for _ in range(5):
            response = client.post("/debug/fail")
            if response.status_code == 500:
                faults += 1
        counters["POST /debug/fail 500"] = faults

    for key in sorted(counters):
        print(f"{key}: {counters[key]}")
    print(f"összes kérés: {sum(counters.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Reprodukálható terhelés a dashboard és a riasztások bizonyításához."""

from __future__ import annotations

import os
import random
import sys
import threading
import time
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

        # Szándékos 5xx a POST /bookings végponton: ez rontja a foglalási SLO-t.
        # Csak staging/dev környezetben engedélyezett (ENABLE_FAULT_INJECTION).
        # Az első hiba után megvárjuk a következő scrape-et, különben a Prometheus
        # csak a létrejött számlálót látná, növekedés nélkül.
        faults = 0
        for index in range(40):
            response = client.post("/bookings", json=jobs[0], headers={"x-fault-inject": "500"})
            if response.status_code == 500:
                faults += 1
            time.sleep(12 if index == 0 else 0.5)
        counters["POST /bookings 500 (injected)"] = faults

    for key in sorted(counters):
        print(f"{key}: {counters[key]}")
    print(f"összes kérés: {sum(counters.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

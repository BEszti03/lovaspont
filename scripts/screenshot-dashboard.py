#!/usr/bin/env python3
"""Grafana dashboard screenshot bizonyíték (helyi, anonim viewer)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = os.getenv(
    "GRAFANA_URL",
    "http://localhost:3000/d/lovaspont-overview/lovaspont-api-es-slo"
    "?from=now-15m&to=now&refresh=5s&kiosk",
)
OUT = Path(os.getenv("SCREENSHOT_PATH", "evidence/20-grafana-dashboard.png"))


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.goto(URL, wait_until="networkidle", timeout=60_000)
        page.wait_for_timeout(12_000)
        page.screenshot(path=str(OUT), full_page=True)
        browser.close()
    print(f"screenshot saved: {OUT} ({OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

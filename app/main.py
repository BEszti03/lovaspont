"""FastAPI alkalmazás belépési pont."""

import logging
import time
import uuid

from fastapi import FastAPI, Request
from prometheus_fastapi_instrumentator import Instrumentator

from app.config import get_settings
from app.logging_setup import configure_logging
from app.routers import bookings, health, horses, instructors

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(
    title="LovasPont API",
    description="Istálló- és lovaglóóra-foglaló rendszer.",
    version=settings.version,
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.exception(
            "request failed",
            extra={
                "event": "request_failed",
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "duration_ms": duration_ms,
            },
        )
        raise
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["x-request-id"] = request_id
    logger.info(
        "request completed",
        extra={
            "event": "request",
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response


Instrumentator(
    should_group_status_codes=False,
    excluded_handlers=["/metrics", "/live"],
).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

app.include_router(horses.router)
app.include_router(instructors.router)
app.include_router(bookings.router)
app.include_router(health.router)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {"service": settings.service_name, "docs": "/docs", "health": "/health"}

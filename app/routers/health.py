import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import get_settings
from app.db import engine

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/live", include_in_schema=False)
def live() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health")
def health() -> JSONResponse:
    settings = get_settings()
    if settings.force_unhealthy:
        logger.error("health check forced unhealthy", extra={"event": "health_failed"})
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unknown", "version": settings.version},
        )
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        logger.exception("database health check failed", extra={"event": "health_failed"})
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "unavailable", "version": settings.version},
        )
    return JSONResponse(
        status_code=200,
        content={"status": "ok", "database": "ok", "version": settings.version},
    )


@router.post("/debug/fail", include_in_schema=False)
def inject_failure() -> None:
    if not get_settings().enable_fault_injection:
        raise HTTPException(status_code=404, detail="Not found")
    logger.warning("fault injection triggered", extra={"event": "fault_injected"})
    raise HTTPException(
        status_code=500,
        detail={"code": "injected_fault", "message": "Szándékos hiba riasztás teszteléséhez."},
    )

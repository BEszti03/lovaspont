"""Környezeti konfiguráció. Minden érték felülírható környezeti változóval."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    service_name: str = "lovaspont-api"
    version: str = "0.1.0"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://lovaspont:lovaspont_dev_only@localhost:5432/lovaspont"

    # Üzleti szabályok – a feladat szerint konfigurálhatók.
    max_daily_hours: float = 4.0
    min_gap_minutes: int = 30
    max_booking_hours: float = 4.0

    # Csak bemutató/teszt célra. Éles környezetben kötelezően false.
    enable_fault_injection: bool = False
    force_unhealthy: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()

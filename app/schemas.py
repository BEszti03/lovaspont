"""API séma (Pydantic v2)."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class HorseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class InstructorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class BookingCreate(BaseModel):
    horse_id: int = Field(gt=0)
    instructor_id: int = Field(gt=0)
    rider_name: str = Field(min_length=1, max_length=120)
    start_time: datetime
    end_time: datetime

    @field_validator("start_time", "end_time")
    @classmethod
    def normalize_timezone(cls, value: datetime) -> datetime:
        return _as_utc(value)


class BookingOut(BaseModel):
    id: int
    horse_id: int
    horse_name: str
    instructor_id: int
    instructor_name: str
    rider_name: str
    start_time: datetime
    end_time: datetime
    created_at: datetime


class HealthOut(BaseModel):
    status: str
    database: str
    version: str


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    detail: ErrorBody

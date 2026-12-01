from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator

SessionKind = Literal["THERAPY", "SUPPORT"]
SessionStatus = Literal["SCHEDULED", "COMPLETED", "CANCELLED", "NO_SHOW"]


class SessionCreate(BaseModel):
    participant_id: str
    provider_id: str
    kind: SessionKind
    title: str = Field(min_length=1, max_length=120)
    starts_at: datetime
    duration_minutes: int = Field(ge=15, le=12 * 60)
    location: str | None = Field(default=None, max_length=200)
    reminder_minutes_before: int = Field(default=30, ge=0, le=24 * 60)
    repeat_weeks: int = Field(default=1, ge=1, le=26)
    # The scheduler's time zone, so weekly repeats keep the same local time across daylight saving.
    time_zone: str = "Australia/Sydney"

    @field_validator("title", "location")
    @classmethod
    def strip(cls, v: str | None) -> str | None:
        return v.strip() if isinstance(v, str) else v

    @field_validator("starts_at")
    @classmethod
    def aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("starts_at must include a time zone offset")
        return v

    @field_validator("time_zone")
    @classmethod
    def valid_zone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError("Unknown time zone") from e
        return v


class StatusUpdate(BaseModel):
    status: SessionStatus


class DraftRequest(BaseModel):
    transcript: str = Field(max_length=50_000)


class NoteBody(BaseModel):
    transcript: str = Field(default="", max_length=50_000)
    summary: str = Field(default="", max_length=20_000)
    goals: str = Field(default="", max_length=20_000)
    activities: str = Field(default="", max_length=20_000)
    observations: str = Field(default="", max_length=20_000)
    next_steps: str = Field(default="", max_length=20_000)
    ai_generated: bool = False
    ai_model: str | None = Field(default=None, max_length=100)
    status: Literal["DRAFT", "FINAL"] = "DRAFT"

    def has_content(self) -> bool:
        return any(s.strip() for s in (self.summary, self.goals, self.activities, self.observations, self.next_steps))

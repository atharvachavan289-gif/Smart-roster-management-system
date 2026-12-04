
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AvailabilityCreate(BaseModel):
    employee_id: int
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    specific_date: date | None = None
    start_time: time | None = None
    end_time: time | None = None
    is_available: bool = True
    reason: str | None = None

    @model_validator(mode="after")
    def validate_availability(self):
        if self.day_of_week is None and self.specific_date is None:
            raise ValueError("Provide day_of_week or specific_date.")

        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("Provide both start_time and end_time.")

        if (
            self.start_time is not None
            and self.end_time is not None
            and self.start_time >= self.end_time
        ):
            raise ValueError("end_time must be after start_time.")

        return self


class AvailabilityResponse(AvailabilityCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

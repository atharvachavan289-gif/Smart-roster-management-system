from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator


class OperatingCalendarCreate(BaseModel):
    brand_id: int
    calendar_date: date
    day_of_week: int = Field(ge=0, le=6)
    is_operating: bool = True
    start_time: str | None = None
    end_time: str | None = None
    exception_reason: str | None = None

    @model_validator(mode="after")
    def validate_times(self):
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError("Provide both start_time and end_time.")

        if self.start_time and self.end_time:
            if self.start_time >= self.end_time:
                raise ValueError("end_time must be after start_time.")

        return self


class OperatingCalendarUpdate(OperatingCalendarCreate):
    pass


class OperatingCalendarResponse(OperatingCalendarCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
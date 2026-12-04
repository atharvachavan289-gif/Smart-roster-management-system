from datetime import date, time
from pydantic import BaseModel, Field, model_validator


class RosterGenerateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    start_date: date
    end_date: date
    created_by: int | None = None
    default_start_time: time = time(9, 0)
    default_end_time: time = time(18, 0)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_request(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        if self.default_end_time <= self.default_start_time:
            raise ValueError("default_end_time must be after default_start_time.")
        if (self.end_date - self.start_date).days > 93:
            raise ValueError("Generate a maximum of 3 months at a time.")
        return self

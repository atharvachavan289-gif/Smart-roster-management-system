
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LeaveCreate(BaseModel):
    employee_id: int
    start_date: date
    end_date: date
    leave_type: str = Field(min_length=1, max_length=50)
    reason: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        return self


class LeaveUpdate(BaseModel):
    status: Literal["pending", "approved", "rejected"]
    reason: str | None = None
    reviewed_by: int | None = None


class LeaveResponse(LeaveCreate):
    id: int
    status: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RosterAssignmentCreate(BaseModel):
    roster_id: int
    employee_id: int
    brand_id: int
    process_id: int
    assignment_date: date
    start_time: time
    end_time: time
    status: str = "assigned"
    assignment_source: str = "manual"
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time.")

        if self.status not in ("assigned", "cancelled"):
            raise ValueError("status must be assigned or cancelled.")

        if self.assignment_source not in ("manual", "automatic"):
            raise ValueError(
                "assignment_source must be manual or automatic."
            )

        return self


class RosterAssignmentUpdate(RosterAssignmentCreate):
    pass


class RosterAssignmentResponse(BaseModel):
    id: int
    roster_id: int
    employee_id: int
    brand_id: int
    process_id: int
    assignment_date: date
    start_time: time
    end_time: time
    status: str
    assignment_source: str
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

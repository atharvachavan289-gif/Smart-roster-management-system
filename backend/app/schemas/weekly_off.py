
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WeeklyOffCreate(BaseModel):
    employee_id: int
    day_of_week: int = Field(ge=0, le=6)
    effective_from: date
    effective_until: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if (
            self.effective_until is not None
            and self.effective_until < self.effective_from
        ):
            raise ValueError("effective_until cannot be before effective_from.")
        return self


class WeeklyOffResponse(WeeklyOffCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class RosterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    start_date: date
    end_date: date
    created_by: int | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be before start_date.")
        return self


class RosterUpdate(RosterCreate):
    pass


class RosterResponse(BaseModel):
    id: int
    name: str
    start_date: date
    end_date: date
    status: str
    created_by: int | None
    published_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field


class PublicHolidayCreate(BaseModel):
    holiday_date: date
    name: str = Field(min_length=1, max_length=150)
    brand_id: int | None = None
    description: str | None = None


class PublicHolidayResponse(PublicHolidayCreate):
    id: int
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PodCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    lead_employee_id: int | None = None
    description: str | None = None


class PodUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    lead_employee_id: int | None = None
    description: str | None = None
    is_active: bool | None = None


class PodResponse(BaseModel):
    id: int
    name: str
    lead_employee_id: int | None
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

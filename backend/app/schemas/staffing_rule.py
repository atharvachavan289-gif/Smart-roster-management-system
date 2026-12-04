from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator


class StaffingRuleCreate(BaseModel):
    brand_id: int
    process_id: int
    day_of_week: int = Field(ge=0, le=6)
    minimum_employees: int = Field(ge=0)
    maximum_employees: int | None = Field(default=None, ge=0)
    is_active: bool = True
    is_operating: bool = True
    works_on_sundays: bool = False
    works_on_public_holidays: bool = False

    @model_validator(mode="after")
    def validate_employee_limits(self):
        if self.maximum_employees is not None and self.maximum_employees < self.minimum_employees:
            raise ValueError("maximum_employees cannot be less than minimum_employees.")
        if not self.is_operating and self.minimum_employees > 0:
            raise ValueError("minimum_employees must be 0 when is_operating is false.")
        return self


class StaffingRuleUpdate(StaffingRuleCreate):
    pass


class StaffingRuleResponse(StaffingRuleCreate):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

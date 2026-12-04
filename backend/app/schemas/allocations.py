from pydantic import BaseModel, Field


class EmployeeProcessLink(BaseModel):
    employee_id: int
    process_id: int


class EmployeePodLink(BaseModel):
    employee_id: int
    pod_id: int
    is_active: bool = True


class BrandProcessLink(BaseModel):
    brand_id: int
    process_id: int


class PodBrandProcessLink(BaseModel):
    pod_id: int
    brand_id: int
    process_id: int


class EmployeeBrandProcessLink(BaseModel):
    employee_id: int
    brand_id: int
    process_id: int
    is_active: bool = True


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.employee import Employee
from app.models.employee_availability import EmployeeAvailability
from app.schemas.availability import AvailabilityCreate, AvailabilityResponse

router = APIRouter(
    prefix="/availability",
    tags=["Employee Availability"],
)


@router.post("", response_model=AvailabilityResponse,
             status_code=status.HTTP_201_CREATED)
def create_availability(data: AvailabilityCreate, db: Session = Depends(get_db)):
    employee = db.get(Employee, data.employee_id)

    if employee is None or not employee.is_active:
        raise HTTPException(status_code=404, detail="Active employee not found.")

    availability = EmployeeAvailability(**data.model_dump())
    db.add(availability)
    db.commit()
    db.refresh(availability)
    return availability


@router.get("", response_model=list[AvailabilityResponse])
def get_availability(
    employee_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = select(EmployeeAvailability).order_by(EmployeeAvailability.id)

    if employee_id is not None:
        query = query.where(EmployeeAvailability.employee_id == employee_id)

    return db.scalars(query).all()


@router.get("/{availability_id}", response_model=AvailabilityResponse)
def get_availability_by_id(
    availability_id: int,
    db: Session = Depends(get_db),
):
    record = db.get(EmployeeAvailability, availability_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Availability not found.")

    return record


@router.delete("/{availability_id}")
def delete_availability(
    availability_id: int,
    db: Session = Depends(get_db),
):
    record = db.get(EmployeeAvailability, availability_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Availability not found.")

    db.delete(record)
    db.commit()

    return {"message": "Availability deleted successfully."}

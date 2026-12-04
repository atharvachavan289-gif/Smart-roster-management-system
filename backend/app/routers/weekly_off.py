
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.employee import Employee
from app.models.employee_weekly_off import EmployeeWeeklyOff
from app.schemas.weekly_off import WeeklyOffCreate, WeeklyOffResponse

router = APIRouter(
    prefix="/weekly-offs",
    tags=["Employee Weekly Offs"],
)


@router.post("", response_model=WeeklyOffResponse,
             status_code=status.HTTP_201_CREATED)
def create_weekly_off(data: WeeklyOffCreate, db: Session = Depends(get_db)):
    employee = db.get(Employee, data.employee_id)

    if employee is None or not employee.is_active:
        raise HTTPException(status_code=404, detail="Active employee not found.")

    record = EmployeeWeeklyOff(**data.model_dump())
    db.add(record)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This weekly off already exists.",
        ) from None

    db.refresh(record)
    return record


@router.get("", response_model=list[WeeklyOffResponse])
def get_weekly_offs(
    employee_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = select(EmployeeWeeklyOff).order_by(EmployeeWeeklyOff.id)

    if employee_id is not None:
        query = query.where(EmployeeWeeklyOff.employee_id == employee_id)

    return db.scalars(query).all()


@router.get("/{weekly_off_id}", response_model=WeeklyOffResponse)
def get_weekly_off(weekly_off_id: int, db: Session = Depends(get_db)):
    record = db.get(EmployeeWeeklyOff, weekly_off_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Weekly off not found.")

    return record


@router.delete("/{weekly_off_id}")
def delete_weekly_off(weekly_off_id: int, db: Session = Depends(get_db)):
    record = db.get(EmployeeWeeklyOff, weekly_off_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Weekly off not found.")

    db.delete(record)
    db.commit()

    return {"message": "Weekly off deleted successfully."}

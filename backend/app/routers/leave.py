
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.employee import Employee
from app.models.employee_leave import EmployeeLeave
from app.schemas.leave import LeaveCreate, LeaveUpdate, LeaveResponse

router = APIRouter(
    prefix="/leaves",
    tags=["Employee Leaves"],
)


@router.post("", response_model=LeaveResponse,
             status_code=status.HTTP_201_CREATED)
def create_leave(data: LeaveCreate, db: Session = Depends(get_db)):
    employee = db.get(Employee, data.employee_id)

    if employee is None or not employee.is_active:
        raise HTTPException(status_code=404, detail="Active employee not found.")

    leave = EmployeeLeave(**data.model_dump())
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return leave


@router.get("", response_model=list[LeaveResponse])
def get_leaves(
    employee_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = select(EmployeeLeave).order_by(EmployeeLeave.id)

    if employee_id is not None:
        query = query.where(EmployeeLeave.employee_id == employee_id)

    return db.scalars(query).all()


@router.get("/{leave_id}", response_model=LeaveResponse)
def get_leave(leave_id: int, db: Session = Depends(get_db)):
    leave = db.get(EmployeeLeave, leave_id)

    if leave is None:
        raise HTTPException(status_code=404, detail="Leave not found.")

    return leave


@router.patch("/{leave_id}", response_model=LeaveResponse)
def update_leave(
    leave_id: int,
    data: LeaveUpdate,
    db: Session = Depends(get_db),
):
    leave = db.get(EmployeeLeave, leave_id)

    if leave is None:
        raise HTTPException(status_code=404, detail="Leave not found.")

    if data.reviewed_by is not None:
        reviewer = db.get(Employee, data.reviewed_by)

        if reviewer is None or not reviewer.is_active:
            raise HTTPException(status_code=404, detail="Active reviewer not found.")

    leave.status = data.status
    leave.reason = data.reason if data.reason is not None else leave.reason
    leave.reviewed_by = data.reviewed_by
    leave.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(leave)
    return leave


@router.delete("/{leave_id}")
def delete_leave(leave_id: int, db: Session = Depends(get_db)):
    leave = db.get(EmployeeLeave, leave_id)

    if leave is None:
        raise HTTPException(status_code=404, detail="Leave not found.")

    db.delete(leave)
    db.commit()

    return {"message": "Leave deleted successfully."}

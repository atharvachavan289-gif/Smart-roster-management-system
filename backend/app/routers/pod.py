from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.pod import Pod
from app.models.employee import Employee
from app.schemas.pod import PodCreate, PodUpdate, PodResponse

router = APIRouter(prefix="/pods", tags=["Pods"])


def _validate_lead(employee_id, db):
    if employee_id is not None:
        employee = db.get(Employee, employee_id)
        if employee is None or not employee.is_active:
            raise HTTPException(400, "Pod lead must be an existing active employee.")


@router.post("", response_model=PodResponse, status_code=201)
def create_pod(data: PodCreate, db: Session = Depends(get_db)):
    _validate_lead(data.lead_employee_id, db)
    pod = Pod(**data.model_dump())
    db.add(pod)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Pod name already exists.") from None
    db.refresh(pod)
    return pod


@router.get("", response_model=list[PodResponse])
def get_pods(active_only: bool = False, db: Session = Depends(get_db)):
    query = select(Pod).order_by(Pod.id)
    if active_only:
        query = query.where(Pod.is_active.is_(True))
    return db.scalars(query).all()


@router.get("/{pod_id}", response_model=PodResponse)
def get_pod(pod_id: int, db: Session = Depends(get_db)):
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise HTTPException(404, "Pod not found.")
    return pod


@router.put("/{pod_id}", response_model=PodResponse)
def update_pod(pod_id: int, data: PodUpdate, db: Session = Depends(get_db)):
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise HTTPException(404, "Pod not found.")
    _validate_lead(data.lead_employee_id, db)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(pod, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Pod name already exists.") from None
    db.refresh(pod)
    return pod


@router.delete("/{pod_id}")
def deactivate_pod(pod_id: int, db: Session = Depends(get_db)):
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise HTTPException(404, "Pod not found.")
    pod.is_active = False
    db.commit()
    return {"message": "Pod deactivated successfully.", "pod_id": pod.id}

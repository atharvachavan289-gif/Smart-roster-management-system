from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.process import Process
from app.schemas.process import ProcessCreate, ProcessUpdate, ProcessResponse

router = APIRouter(prefix="/processes", tags=["Processes"])


@router.post("", response_model=ProcessResponse, status_code=201)
def create_process(data: ProcessCreate, db: Session = Depends(get_db)):
    process = Process(**data.model_dump())
    db.add(process)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Process name or code already exists.") from None
    db.refresh(process)
    return process


@router.get("", response_model=list[ProcessResponse])
def get_processes(active_only: bool = False, db: Session = Depends(get_db)):
    query = select(Process).order_by(Process.id)
    if active_only:
        query = query.where(Process.is_active.is_(True))
    return db.scalars(query).all()


@router.get("/{process_id}", response_model=ProcessResponse)
def get_process(process_id: int, db: Session = Depends(get_db)):
    process = db.get(Process, process_id)
    if process is None:
        raise HTTPException(404, "Process not found.")
    return process


@router.put("/{process_id}", response_model=ProcessResponse)
def update_process(process_id: int, data: ProcessUpdate, db: Session = Depends(get_db)):
    process = db.get(Process, process_id)
    if process is None:
        raise HTTPException(404, "Process not found.")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(process, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Process name or code already exists.") from None
    db.refresh(process)
    return process


@router.delete("/{process_id}")
def deactivate_process(process_id: int, db: Session = Depends(get_db)):
    process = db.get(Process, process_id)
    if process is None:
        raise HTTPException(404, "Process not found.")
    process.is_active = False
    db.commit()
    return {"message": "Process deactivated successfully.", "process_id": process.id}

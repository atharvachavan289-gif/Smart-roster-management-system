from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.brand import Brand
from app.models.operating_calendar import OperatingCalendar
from app.schemas.operating_calendar import (
    OperatingCalendarCreate,
    OperatingCalendarUpdate,
    OperatingCalendarResponse,
)

router = APIRouter(
    prefix="/operating-calendar",
    tags=["Operating Calendar"],
)


@router.post(
    "",
    response_model=OperatingCalendarResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_calendar_entry(
    data: OperatingCalendarCreate,
    db: Session = Depends(get_db),
):
    brand = db.get(Brand, data.brand_id)

    if brand is None or not brand.is_active:
        raise HTTPException(status_code=404, detail="Active brand not found.")

    entry = OperatingCalendar(**data.model_dump())
    db.add(entry)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Calendar entry already exists for this brand and date.",
        ) from None

    db.refresh(entry)
    return entry


@router.get("", response_model=list[OperatingCalendarResponse])
def get_calendar_entries(
    brand_id: int | None = None,
    db: Session = Depends(get_db),
):
    query = select(OperatingCalendar).order_by(
        OperatingCalendar.calendar_date
    )

    if brand_id is not None:
        query = query.where(OperatingCalendar.brand_id == brand_id)

    return db.scalars(query).all()


@router.get("/{entry_id}", response_model=OperatingCalendarResponse)
def get_calendar_entry(
    entry_id: int,
    db: Session = Depends(get_db),
):
    entry = db.get(OperatingCalendar, entry_id)

    if entry is None:
        raise HTTPException(status_code=404, detail="Calendar entry not found.")

    return entry


@router.put("/{entry_id}", response_model=OperatingCalendarResponse)
def update_calendar_entry(
    entry_id: int,
    data: OperatingCalendarUpdate,
    db: Session = Depends(get_db),
):
    entry = db.get(OperatingCalendar, entry_id)

    if entry is None:
        raise HTTPException(status_code=404, detail="Calendar entry not found.")

    brand = db.get(Brand, data.brand_id)

    if brand is None or not brand.is_active:
        raise HTTPException(status_code=404, detail="Active brand not found.")

    for key, value in data.model_dump().items():
        setattr(entry, key, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Another calendar entry already exists for this brand and date.",
        ) from None

    db.refresh(entry)
    return entry


@router.delete("/{entry_id}")
def delete_calendar_entry(
    entry_id: int,
    db: Session = Depends(get_db),
):
    entry = db.get(OperatingCalendar, entry_id)

    if entry is None:
        raise HTTPException(status_code=404, detail="Calendar entry not found.")

    db.delete(entry)
    db.commit()

    return {"message": "Calendar entry deleted successfully."}
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.brand import Brand
from app.models.public_holiday import PublicHoliday
from app.schemas.public_holiday import PublicHolidayCreate, PublicHolidayResponse

router = APIRouter(prefix="/public-holidays", tags=["Public Holidays"])


@router.post("", response_model=PublicHolidayResponse, status_code=status.HTTP_201_CREATED)
def create_public_holiday(data: PublicHolidayCreate, db: Session = Depends(get_db)):
    if data.brand_id is not None:
        brand = db.get(Brand, data.brand_id)
        if brand is None or not brand.is_active:
            raise HTTPException(404, "Active brand not found.")
    holiday = PublicHoliday(**data.model_dump())
    db.add(holiday)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This public holiday already exists for the selected scope.") from None
    db.refresh(holiday)
    return holiday


@router.get("", response_model=list[PublicHolidayResponse])
def list_public_holidays(brand_id: int | None = None, year: int | None = None, db: Session = Depends(get_db)):
    query = select(PublicHoliday).order_by(PublicHoliday.holiday_date, PublicHoliday.name)
    if brand_id is not None:
        query = query.where((PublicHoliday.brand_id == brand_id) | (PublicHoliday.brand_id.is_(None)))
    if year is not None:
        from datetime import date
        query = query.where(PublicHoliday.holiday_date >= date(year, 1, 1), PublicHoliday.holiday_date < date(year + 1, 1, 1))
    return db.scalars(query).all()


@router.delete("/{holiday_id}")
def delete_public_holiday(holiday_id: int, db: Session = Depends(get_db)):
    holiday = db.get(PublicHoliday, holiday_id)
    if holiday is None:
        raise HTTPException(404, "Public holiday not found.")
    db.delete(holiday)
    db.commit()
    return {"message": "Public holiday deleted successfully."}

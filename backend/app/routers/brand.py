from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.brand import Brand
from app.schemas.brand import BrandCreate, BrandUpdate, BrandResponse

router = APIRouter(prefix="/brands", tags=["Brands"])


@router.post("", response_model=BrandResponse, status_code=201)
def create_brand(data: BrandCreate, db: Session = Depends(get_db)):
    brand = Brand(**data.model_dump())
    db.add(brand)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Brand name already exists.") from None
    db.refresh(brand)
    return brand


@router.get("", response_model=list[BrandResponse])
def get_brands(active_only: bool = False, db: Session = Depends(get_db)):
    query = select(Brand).order_by(Brand.id)
    if active_only:
        query = query.where(Brand.is_active.is_(True))
    return db.scalars(query).all()


@router.get("/{brand_id}", response_model=BrandResponse)
def get_brand(brand_id: int, db: Session = Depends(get_db)):
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found.")
    return brand


@router.put("/{brand_id}", response_model=BrandResponse)
def update_brand(brand_id: int, data: BrandUpdate, db: Session = Depends(get_db)):
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found.")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(brand, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Brand name already exists.") from None
    db.refresh(brand)
    return brand


@router.delete("/{brand_id}")
def deactivate_brand(brand_id: int, db: Session = Depends(get_db)):
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found.")
    brand.is_active = False
    db.commit()
    return {"message": "Brand deactivated successfully.", "brand_id": brand.id}

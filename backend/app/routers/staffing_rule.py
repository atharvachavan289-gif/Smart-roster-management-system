
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.brand import Brand
from app.models.process import Process
from app.models.staffing_rule import StaffingRule
from app.schemas.staffing_rule import (
    StaffingRuleCreate,
    StaffingRuleUpdate,
    StaffingRuleResponse,
)

router = APIRouter(
    prefix="/staffing-rules",
    tags=["Staffing Rules"],
)


def validate_references(data, db):
    brand = db.get(Brand, data.brand_id)
    if brand is None or not brand.is_active:
        raise HTTPException(status_code=404, detail="Active brand not found.")

    process = db.get(Process, data.process_id)
    if process is None or not process.is_active:
        raise HTTPException(status_code=404, detail="Active process not found.")


@router.post(
    "",
    response_model=StaffingRuleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_staffing_rule(
    data: StaffingRuleCreate,
    db: Session = Depends(get_db),
):
    validate_references(data, db)

    rule = StaffingRule(**data.model_dump())
    db.add(rule)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A staffing rule already exists for this brand, process and day.",
        ) from None

    db.refresh(rule)
    return rule


@router.get("", response_model=list[StaffingRuleResponse])
def get_staffing_rules(
    brand_id: int | None = None,
    process_id: int | None = None,
    day_of_week: int | None = None,
    db: Session = Depends(get_db),
):
    query = select(StaffingRule).order_by(
        StaffingRule.brand_id,
        StaffingRule.process_id,
        StaffingRule.day_of_week,
    )

    if brand_id is not None:
        query = query.where(StaffingRule.brand_id == brand_id)

    if process_id is not None:
        query = query.where(StaffingRule.process_id == process_id)

    if day_of_week is not None:
        if day_of_week < 0 or day_of_week > 6:
            raise HTTPException(
                status_code=422,
                detail="day_of_week must be between 0 and 6.",
            )
        query = query.where(StaffingRule.day_of_week == day_of_week)

    return db.scalars(query).all()


@router.get("/{rule_id}", response_model=StaffingRuleResponse)
def get_staffing_rule(
    rule_id: int,
    db: Session = Depends(get_db),
):
    rule = db.get(StaffingRule, rule_id)

    if rule is None:
        raise HTTPException(status_code=404, detail="Staffing rule not found.")

    return rule


@router.put("/{rule_id}", response_model=StaffingRuleResponse)
def update_staffing_rule(
    rule_id: int,
    data: StaffingRuleUpdate,
    db: Session = Depends(get_db),
):
    rule = db.get(StaffingRule, rule_id)

    if rule is None:
        raise HTTPException(status_code=404, detail="Staffing rule not found.")

    validate_references(data, db)

    for key, value in data.model_dump().items():
        setattr(rule, key, value)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A staffing rule already exists for this brand, process and day.",
        ) from None

    db.refresh(rule)
    return rule


@router.delete("/{rule_id}")
def delete_staffing_rule(
    rule_id: int,
    db: Session = Depends(get_db),
):
    rule = db.get(StaffingRule, rule_id)

    if rule is None:
        raise HTTPException(status_code=404, detail="Staffing rule not found.")

    db.delete(rule)
    db.commit()

    return {"message": "Staffing rule deleted successfully."}

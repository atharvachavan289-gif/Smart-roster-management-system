
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.roster import Roster
from app.models.employee import Employee
from app.models.roster_assignment import RosterAssignment
from app.models.roster_conflict import RosterConflict
from app.schemas.roster import (
    RosterCreate,
    RosterUpdate,
    RosterResponse,
)

router = APIRouter(
    prefix="/rosters",
    tags=["Rosters"],
)


@router.post(
    "",
    response_model=RosterResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_roster(
    data: RosterCreate,
    db: Session = Depends(get_db),
):
    if data.created_by is not None:
        employee = db.get(Employee, data.created_by)
        if employee is None or not employee.is_active:
            raise HTTPException(
                status_code=404,
                detail="Active employee not found.",
            )

    roster = Roster(**data.model_dump())
    db.add(roster)
    db.commit()
    db.refresh(roster)
    return roster


@router.get("", response_model=list[RosterResponse])
def get_rosters(
    roster_status: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(Roster).order_by(Roster.start_date)

    if roster_status is not None:
        query = query.where(Roster.status == roster_status)

    return db.scalars(query).all()


@router.get("/{roster_id}", response_model=RosterResponse)
def get_roster(
    roster_id: int,
    db: Session = Depends(get_db),
):
    roster = db.get(Roster, roster_id)

    if roster is None:
        raise HTTPException(
            status_code=404,
            detail="Roster not found.",
        )

    return roster


@router.put("/{roster_id}", response_model=RosterResponse)
def update_roster(
    roster_id: int,
    data: RosterUpdate,
    db: Session = Depends(get_db),
):
    roster = db.get(Roster, roster_id)

    if roster is None:
        raise HTTPException(
            status_code=404,
            detail="Roster not found.",
        )

    if roster.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft rosters can be updated.",
        )

    if data.created_by is not None:
        employee = db.get(Employee, data.created_by)
        if employee is None or not employee.is_active:
            raise HTTPException(
                status_code=404,
                detail="Active employee not found.",
            )

    for key, value in data.model_dump().items():
        setattr(roster, key, value)

    db.commit()
    db.refresh(roster)
    return roster


@router.delete("/{roster_id}")
def delete_roster(
    roster_id: int,
    db: Session = Depends(get_db),
):
    roster = db.get(Roster, roster_id)

    if roster is None:
        raise HTTPException(
            status_code=404,
            detail="Roster not found.",
        )

    if roster.status != "draft":
        raise HTTPException(
            status_code=400,
            detail="Only draft rosters can be deleted.",
        )

    db.execute(delete(RosterConflict).where(RosterConflict.roster_id == roster_id))
    db.execute(delete(RosterAssignment).where(RosterAssignment.roster_id == roster_id))
    db.delete(roster)
    db.commit()

    return {"message": "Draft roster deleted successfully."}

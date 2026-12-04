from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.roster_assignment import RosterAssignment
from app.schemas.roster_assignment import (
    RosterAssignmentCreate,
    RosterAssignmentUpdate,
    RosterAssignmentResponse,
)
from app.services.scheduling import assignment_issues

router = APIRouter(prefix="/roster-assignments", tags=["Roster Assignments"])


def _validate(data, db: Session, exclude_id: int | None = None):
    issues = assignment_issues(db, data, exclude_id=exclude_id)
    if issues:
        raise HTTPException(status_code=409, detail={"message": "Assignment violates scheduling rules.", "issues": issues})


@router.post("", response_model=RosterAssignmentResponse, status_code=status.HTTP_201_CREATED)
def create_assignment(data: RosterAssignmentCreate, db: Session = Depends(get_db)):
    if data.status == "assigned":
        _validate(data, db)
    else:
        # Cancelled rows are retained for audit, but must still reference a real draft roster.
        from app.models.roster import Roster
        roster = db.get(Roster, data.roster_id)
        if roster is None or roster.status != "draft":
            raise HTTPException(400, "Cancelled assignment must belong to an existing draft roster.")
        if not roster.start_date <= data.assignment_date <= roster.end_date:
            raise HTTPException(400, "Assignment date must fall within the roster date range.")
    assignment = RosterAssignment(**data.model_dump())
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.get("", response_model=list[RosterAssignmentResponse])
def list_assignments(
    roster_id: int | None = None,
    employee_id: int | None = None,
    brand_id: int | None = None,
    process_id: int | None = None,
    assignment_date: date | None = None,
    db: Session = Depends(get_db),
):
    query = select(RosterAssignment).order_by(RosterAssignment.assignment_date, RosterAssignment.start_time, RosterAssignment.id)
    for field, value in ((RosterAssignment.roster_id, roster_id), (RosterAssignment.employee_id, employee_id),
                         (RosterAssignment.brand_id, brand_id), (RosterAssignment.process_id, process_id),
                         (RosterAssignment.assignment_date, assignment_date)):
        if value is not None:
            query = query.where(field == value)
    return db.scalars(query).all()


@router.get("/{assignment_id}", response_model=RosterAssignmentResponse)
def get_assignment(assignment_id: int, db: Session = Depends(get_db)):
    assignment = db.get(RosterAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(404, "Roster assignment not found.")
    return assignment


@router.put("/{assignment_id}", response_model=RosterAssignmentResponse)
def update_assignment(assignment_id: int, data: RosterAssignmentUpdate, db: Session = Depends(get_db)):
    assignment = db.get(RosterAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(404, "Roster assignment not found.")
    from app.models.roster import Roster
    parent_roster = db.get(Roster, assignment.roster_id)
    if parent_roster is None or parent_roster.status != "draft":
        raise HTTPException(400, "Assignments can only be changed in draft rosters.")
    if data.status == "assigned":
        _validate(data, db, exclude_id=assignment_id)
    for field, value in data.model_dump().items():
        setattr(assignment, field, value)
    db.commit()
    db.refresh(assignment)
    return assignment


@router.delete("/{assignment_id}")
def delete_assignment(assignment_id: int, db: Session = Depends(get_db)):
    from app.models.roster import Roster
    assignment = db.get(RosterAssignment, assignment_id)
    if assignment is None:
        raise HTTPException(404, "Roster assignment not found.")
    roster = db.get(Roster, assignment.roster_id)
    if roster is None or roster.status != "draft":
        raise HTTPException(400, "Assignments can only be deleted from draft rosters.")
    db.delete(assignment)
    db.commit()
    return {"message": "Roster assignment deleted successfully."}

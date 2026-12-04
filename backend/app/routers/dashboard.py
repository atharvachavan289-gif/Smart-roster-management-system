from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.employee import Employee
from app.models.brand import Brand
from app.models.process import Process
from app.models.pod import Pod
from app.models.roster import Roster
from app.models.roster_assignment import RosterAssignment
from app.models.roster_conflict import RosterConflict
from app.models.staffing_rule import StaffingRule

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def dashboard_summary(roster_id: int | None = None, db: Session = Depends(get_db)):
    active_employees = db.scalar(select(func.count(Employee.id)).where(Employee.is_active.is_(True))) or 0
    active_brands = db.scalar(select(func.count(Brand.id)).where(Brand.is_active.is_(True))) or 0
    active_processes = db.scalar(select(func.count(Process.id)).where(Process.is_active.is_(True))) or 0
    active_pods = db.scalar(select(func.count(Pod.id)).where(Pod.is_active.is_(True))) or 0
    total_rosters = db.scalar(select(func.count(Roster.id))) or 0
    assignments = 0
    open_conflicts = 0
    requirements = db.scalar(select(func.count(StaffingRule.id)).where(StaffingRule.is_active.is_(True))) or 0
    if roster_id is not None:
        if db.get(Roster, roster_id) is None:
            raise HTTPException(404, "Roster not found.")
        assignments = db.scalar(select(func.count(RosterAssignment.id)).where(
            RosterAssignment.roster_id == roster_id,
            RosterAssignment.status == "assigned",
        )) or 0
        open_conflicts = db.scalar(select(func.count(RosterConflict.id)).where(
            RosterConflict.roster_id == roster_id,
            RosterConflict.status == "open",
        )) or 0
    return {
        "active_employees": active_employees,
        "active_brands": active_brands,
        "active_processes": active_processes,
        "active_pods": active_pods,
        "total_rosters": total_rosters,
        "active_staffing_rules": requirements,
        "selected_roster_id": roster_id,
        "selected_roster_assignments": assignments,
        "selected_roster_open_conflicts": open_conflicts,
    }

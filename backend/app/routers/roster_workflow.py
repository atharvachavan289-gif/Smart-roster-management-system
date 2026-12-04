from __future__ import annotations

import csv
import io
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.associations import employee_processes, employee_pods, employee_brand_processes
from app.models.brand import Brand
from app.models.employee import Employee
from app.models.pod import Pod
from app.models.process import Process
from app.models.roster import Roster
from app.models.roster_assignment import RosterAssignment
from app.models.roster_conflict import RosterConflict
from app.models.staffing_rule import StaffingRule
from app.models.employee_weekly_off import EmployeeWeeklyOff
from app.models.employee_leave import EmployeeLeave
from app.models.employee_availability import EmployeeAvailability
from app.models.public_holiday import PublicHoliday
from app.models.operating_calendar import OperatingCalendar
from app.schemas.roster_generate import RosterGenerateRequest
from app.services.scheduling import (
    assignment_issues,
    batch_assignment_issues,
    get_calendar_entry,
    get_staffing_rule,
    is_process_operating,
)

router = APIRouter(prefix="/rosters", tags=["Roster Workflow"])


class ConflictResolution(BaseModel):
    resolution_notes: str = Field(min_length=1, max_length=2000)
    resolved_by: int | None = None


def _eligible_employees(db: Session, brand_id: int, process_id: int) -> list[Employee]:
    query = (
        select(Employee)
        .join(employee_processes, employee_processes.c.employee_id == Employee.id)
        .join(employee_brand_processes, employee_brand_processes.c.employee_id == Employee.id)
        .join(employee_pods, employee_pods.c.employee_id == Employee.id)
        .where(
            Employee.is_active.is_(True),
            employee_processes.c.process_id == process_id,
            employee_brand_processes.c.brand_id == brand_id,
            employee_brand_processes.c.process_id == process_id,
            employee_brand_processes.c.is_active.is_(True),
            employee_pods.c.is_active.is_(True),
        )
        .distinct()
        .order_by(Employee.id)
    )
    return db.scalars(query).all()


def _weekly_hours_and_days(db: Session, employee_id: int, on_date: date) -> tuple[Decimal, int]:
    week_start = on_date - timedelta(days=on_date.weekday())
    week_end = week_start + timedelta(days=6)
    records = db.scalars(select(RosterAssignment).where(
        RosterAssignment.employee_id == employee_id,
        RosterAssignment.assignment_date >= week_start,
        RosterAssignment.assignment_date <= week_end,
        RosterAssignment.status == "assigned",
    )).all()
    dates = {a.assignment_date for a in records}
    intervals: dict[date, set[tuple[time, time]]] = defaultdict(set)
    for a in records:
        intervals[a.assignment_date].add((a.start_time, a.end_time))
    total = Decimal("0")
    for d, vals in intervals.items():
        cursor = None
        seconds = 0
        for start, end in sorted(vals):
            if cursor is None or start > cursor:
                seconds += (datetime.combine(d, end) - datetime.combine(d, start)).total_seconds()
                cursor = end
            elif end > cursor:
                seconds += (datetime.combine(d, end) - datetime.combine(d, cursor)).total_seconds()
                cursor = end
        total += Decimal(str(seconds / 3600))
    return total, len(dates)


def _sort_candidates(db: Session, candidates: list[Employee], on_date: date) -> list[Employee]:
    scored = []
    for employee in candidates:
        hours, days = _weekly_hours_and_days(db, employee.id, on_date)
        scored.append((hours, days, employee.id, employee))
    return [item[3] for item in sorted(scored, key=lambda item: item[:3])]


def _calendar_shift(db: Session, brand_id: int, on_date: date, default_start: time, default_end: time) -> tuple[time, time]:
    entry = get_calendar_entry(db, brand_id, on_date)
    if entry and entry.start_time and entry.end_time:
        return time.fromisoformat(entry.start_time), time.fromisoformat(entry.end_time)
    return default_start, default_end


def _make_assignment_data(roster_id: int, employee_id: int, brand_id: int, process_id: int, on_date: date, start: time, end: time):
    return type("AssignmentInput", (), {
        "roster_id": roster_id, "employee_id": employee_id, "brand_id": brand_id,
        "process_id": process_id, "assignment_date": on_date, "start_time": start,
        "end_time": end, "status": "assigned", "assignment_source": "automatic",
    })()


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_monthly_roster(data: RosterGenerateRequest, db: Session = Depends(get_db)):
    if data.created_by is not None:
        creator = db.get(Employee, data.created_by)
        if creator is None or not creator.is_active:
            raise HTTPException(404, "Active roster creator not found.")

    roster = Roster(
        name=data.name,
        start_date=data.start_date,
        end_date=data.end_date,
        created_by=data.created_by,
        notes=data.notes,
        status="draft",
    )
    db.add(roster)
    db.flush()

    rules = db.scalars(select(StaffingRule).where(
        StaffingRule.is_active.is_(True), StaffingRule.minimum_employees > 0,
    ).order_by(StaffingRule.brand_id, StaffingRule.process_id, StaffingRule.day_of_week)).all()
    if not rules:
        db.commit()
        return {"roster": {"id": roster.id, "name": roster.name, "start_date": roster.start_date,
                           "end_date": roster.end_date, "status": roster.status},
                "generated_assignments": 0, "requirements_without_full_staffing": 0,
                "validation": {"assignments_checked": 0, "assignment_issues": 0, "coverage_gaps": 0,
                               "overstaffing_issues": 0, "open_conflicts": 0, "publish_ready": True, "conflicts": []},
                "message": "Draft roster created. Add active staffing rules to generate assignments."}

    # Cache eligible employees once per brand/process; this avoids thousands of
    # repeated relationship queries during a month-long generation run.
    candidate_map: dict[tuple[int, int], list[Employee]] = {}
    for rule in rules:
        key = (rule.brand_id, rule.process_id)
        if key not in candidate_map:
            candidate_map[key] = _eligible_employees(db, rule.brand_id, rule.process_id)

    employee_ids = {employee.id for candidates in candidate_map.values() for employee in candidates}
    brand_ids = {rule.brand_id for rule in rules}
    relevant_start = data.start_date - timedelta(days=6)
    relevant_end = data.end_date + timedelta(days=6)

    employee_map = {e.id: e for e in db.scalars(select(Employee).where(Employee.id.in_(employee_ids))).all()} if employee_ids else {}
    weekly_offs = db.scalars(select(EmployeeWeeklyOff).where(
        EmployeeWeeklyOff.employee_id.in_(employee_ids),
        EmployeeWeeklyOff.effective_from <= data.end_date,
        (EmployeeWeeklyOff.effective_until.is_(None) | (EmployeeWeeklyOff.effective_until >= data.start_date)),
    )).all() if employee_ids else []
    leaves = db.scalars(select(EmployeeLeave).where(
        EmployeeLeave.employee_id.in_(employee_ids), EmployeeLeave.status == "approved",
        EmployeeLeave.start_date <= data.end_date, EmployeeLeave.end_date >= data.start_date,
    )).all() if employee_ids else []
    availability_rows = db.scalars(select(EmployeeAvailability).where(
        EmployeeAvailability.employee_id.in_(employee_ids)
    )).all() if employee_ids else []
    availability_map: dict[int, list[EmployeeAvailability]] = defaultdict(list)
    for row in availability_rows:
        availability_map[row.employee_id].append(row)

    calendars = db.scalars(select(OperatingCalendar).where(
        OperatingCalendar.brand_id.in_(brand_ids),
        OperatingCalendar.calendar_date >= data.start_date,
        OperatingCalendar.calendar_date <= data.end_date,
    )).all()
    calendar_map = {(row.brand_id, row.calendar_date): row for row in calendars}
    holidays = db.scalars(select(PublicHoliday).where(
        PublicHoliday.holiday_date >= data.start_date,
        PublicHoliday.holiday_date <= data.end_date,
        (PublicHoliday.brand_id.is_(None) | PublicHoliday.brand_id.in_(brand_ids)),
    )).all()
    global_holidays = {h.holiday_date for h in holidays if h.brand_id is None}
    brand_holidays = {(h.brand_id, h.holiday_date) for h in holidays if h.brand_id is not None}

    # Carry forward assignments already made in other rosters so that shifts,
    # weekly working days and weekly hours remain consistent across roster periods.
    existing = db.scalars(select(RosterAssignment).where(
        RosterAssignment.employee_id.in_(employee_ids) if employee_ids else RosterAssignment.id < 0,
        RosterAssignment.assignment_date >= relevant_start,
        RosterAssignment.assignment_date <= relevant_end,
        RosterAssignment.status == "assigned",
    )).all()
    employee_day_intervals: dict[tuple[int, date], list[tuple[int | None, int, int, time, time, int | None]]] = defaultdict(list)
    week_intervals: dict[tuple[int, date], set[tuple[date, time, time]]] = defaultdict(set)
    week_days: dict[tuple[int, date], set[date]] = defaultdict(set)
    for row in existing:
        employee_day_intervals[(row.employee_id, row.assignment_date)].append(
            (row.id, row.brand_id, row.process_id, row.start_time, row.end_time, row.roster_id)
        )
        week_start = row.assignment_date - timedelta(days=row.assignment_date.weekday())
        week_intervals[(row.employee_id, week_start)].add((row.assignment_date, row.start_time, row.end_time))
        week_days[(row.employee_id, week_start)].add(row.assignment_date)

    all_brand_ids = {r.brand_id for r in rules}
    all_process_ids = {r.process_id for r in rules}
    existing_counts_rows = db.execute(select(
        RosterAssignment.brand_id, RosterAssignment.process_id, RosterAssignment.assignment_date,
        func.count(RosterAssignment.id),
    ).where(
        RosterAssignment.brand_id.in_(all_brand_ids),
        RosterAssignment.process_id.in_(all_process_ids),
        RosterAssignment.assignment_date >= data.start_date,
        RosterAssignment.assignment_date <= data.end_date,
        RosterAssignment.status == "assigned",
    ).group_by(RosterAssignment.brand_id, RosterAssignment.process_id, RosterAssignment.assignment_date)).all()
    staffing_counts = {(r[0], r[1], r[2]): r[3] for r in existing_counts_rows}

    rules_by_weekday: dict[int, list[StaffingRule]] = defaultdict(list)
    for rule in rules:
        rules_by_weekday[rule.day_of_week].append(rule)

    def is_open(rule: StaffingRule, on_date: date) -> bool:
        calendar = calendar_map.get((rule.brand_id, on_date))
        if not rule.is_operating:
            return False
        if calendar is not None:
            return bool(calendar.is_operating)
        if on_date.weekday() == 6 and not rule.works_on_sundays:
            return False
        if (on_date in global_holidays or (rule.brand_id, on_date) in brand_holidays) and not rule.works_on_public_holidays:
            return False
        return True

    def is_available_for(employee_id: int, on_date: date, start: time, end: time) -> bool:
        records = availability_map.get(employee_id, [])
        date_rows = [r for r in records if r.specific_date == on_date]
        effective = date_rows or [r for r in records if r.day_of_week == on_date.weekday()]
        if not effective:
            return True
        for row in effective:
            if not row.is_available and (row.start_time is None or row.end_time is None or
                                         (row.start_time < end and row.end_time > start)):
                return False
        allowed = [r for r in effective if r.is_available]
        return any((r.start_time is None and r.end_time is None) or
                   (r.start_time is not None and r.end_time is not None and r.start_time <= start and r.end_time >= end)
                   for r in allowed)

    def weekly_hours(employee_id: int, on_date: date, proposed: tuple[date, time, time]) -> Decimal:
        week_start = on_date - timedelta(days=on_date.weekday())
        intervals = set(week_intervals.get((employee_id, week_start), set()))
        intervals.add(proposed)
        by_day: dict[date, set[tuple[time, time]]] = defaultdict(set)
        for d, st, en in intervals:
            by_day[d].add((st, en))
        seconds = 0
        for d, day_intervals in by_day.items():
            cursor = None
            for st, en in sorted(day_intervals):
                if cursor is None or st > cursor:
                    seconds += (datetime.combine(d, en) - datetime.combine(d, st)).total_seconds()
                    cursor = en
                elif en > cursor:
                    seconds += (datetime.combine(d, en) - datetime.combine(d, cursor)).total_seconds()
                    cursor = en
        return Decimal(str(seconds / 3600))

    def can_assign(employee: Employee, rule: StaffingRule, on_date: date, start: time, end: time) -> bool:
        if employee.employment_start_date and on_date < employee.employment_start_date:
            return False
        if employee.employment_end_date and on_date > employee.employment_end_date:
            return False
        if any(o.employee_id == employee.id and o.day_of_week == on_date.weekday() and
               o.effective_from <= on_date and (o.effective_until is None or o.effective_until >= on_date)
               for o in weekly_offs):
            return False
        if any(l.employee_id == employee.id and l.start_date <= on_date <= l.end_date for l in leaves):
            return False
        if not is_available_for(employee.id, on_date, start, end):
            return False
        calendar = calendar_map.get((rule.brand_id, on_date))
        if calendar and calendar.is_operating and calendar.start_time and calendar.end_time:
            try:
                if start < time.fromisoformat(calendar.start_time) or end > time.fromisoformat(calendar.end_time):
                    return False
            except ValueError:
                return False

        for _, other_brand, other_process, other_start, other_end, _ in employee_day_intervals.get((employee.id, on_date), []):
            if other_start >= end or other_end <= start:
                continue
            same_shared_shift = (other_brand == rule.brand_id and other_process != rule.process_id and
                                 other_start == start and other_end == end)
            if not same_shared_shift:
                return False

        week_start = on_date - timedelta(days=on_date.weekday())
        day_count = len(week_days.get((employee.id, week_start), set()) | {on_date})
        if employee.max_days_per_week is not None and day_count > employee.max_days_per_week:
            return False
        if employee.max_hours_per_week is not None and weekly_hours(employee.id, on_date, (on_date, start, end)) > employee.max_hours_per_week:
            return False
        maximum = rule.maximum_employees
        if maximum is not None and staffing_counts.get((rule.brand_id, rule.process_id, on_date), 0) >= maximum:
            return False
        return True

    total_created = 0
    unfilled_requirements = 0
    current_date = data.start_date
    while current_date <= data.end_date:
        for rule in rules_by_weekday.get(current_date.weekday(), []):
            if not is_open(rule, current_date):
                continue
            calendar_for_shift = calendar_map.get((rule.brand_id, current_date))
            if calendar_for_shift and calendar_for_shift.start_time and calendar_for_shift.end_time:
                start, end = time.fromisoformat(calendar_for_shift.start_time), time.fromisoformat(calendar_for_shift.end_time)
            else:
                start, end = data.default_start_time, data.default_end_time
            candidates = candidate_map.get((rule.brand_id, rule.process_id), [])
            assigned_for_rule = 0
            while assigned_for_rule < rule.minimum_employees:
                week_start = current_date - timedelta(days=current_date.weekday())
                # Keep explicitly assigned primary resources ahead of later-added
                # relief resources. A candidate is still skipped whenever a hard
                # constraint (leave, weekly off, availability, overlap, capacity)
                # prevents the assignment, so relief staff are selected only when
                # the primary resource cannot cover the requirement. Within the
                # same priority band, balance weekly hours and days.
                ranked = sorted(candidates, key=lambda e: (
                    e.id,
                    weekly_hours(e.id, current_date, (current_date, start, end)),
                    len(week_days.get((e.id, week_start), set()) | {current_date}),
                ))
                chosen = next((employee for employee in ranked if can_assign(employee, rule, current_date, start, end)), None)
                if chosen is None:
                    break
                db.add(RosterAssignment(
                    roster_id=roster.id,
                    employee_id=chosen.id,
                    brand_id=rule.brand_id,
                    process_id=rule.process_id,
                    assignment_date=current_date,
                    start_time=start,
                    end_time=end,
                    status="assigned",
                    assignment_source="automatic",
                    notes="Generated by Smart Roster Management System",
                ))
                employee_day_intervals[(chosen.id, current_date)].append((None, rule.brand_id, rule.process_id, start, end, roster.id))
                week_intervals[(chosen.id, week_start)].add((current_date, start, end))
                week_days[(chosen.id, week_start)].add(current_date)
                staffing_counts[(rule.brand_id, rule.process_id, current_date)] = staffing_counts.get((rule.brand_id, rule.process_id, current_date), 0) + 1
                assigned_for_rule += 1
                total_created += 1
            if assigned_for_rule < rule.minimum_employees:
                unfilled_requirements += 1
        current_date += timedelta(days=1)

    db.commit()
    db.refresh(roster)
    validation = _validate_roster(db, roster)
    return {
        "roster": {
            "id": roster.id,
            "name": roster.name,
            "start_date": roster.start_date,
            "end_date": roster.end_date,
            "status": roster.status,
        },
        "generated_assignments": total_created,
        "requirements_without_full_staffing": unfilled_requirements,
        "validation": validation,
        "message": "Draft roster generated. Review conflicts and coverage before publishing.",
    }


def _add_conflict(db: Session, roster_id: int, conflict_type: str, description: str,
                  assignment_id: int | None = None, employee_id: int | None = None,
                  severity: str = "error"):
    db.add(RosterConflict(
        roster_id=roster_id,
        assignment_id=assignment_id,
        employee_id=employee_id,
        conflict_type=conflict_type,
        severity=severity,
        description=description,
        status="open",
    ))


def _conflict_type(message: str) -> str:
    lowered = message.lower()
    if "weekly off" in lowered:
        return "weekly_off_conflict"
    if "leave" in lowered or "comp-off" in lowered:
        return "leave_conflict"
    if "availability" in lowered or "unavailable" in lowered:
        return "availability_conflict"
    if "overlapping" in lowered:
        return "overlapping_assignment"
    if "operat" in lowered or "closed" in lowered or "holiday" in lowered or "sunday" in lowered:
        return "operating_rule_conflict"
    if "maximum" in lowered or "weekly limit" in lowered:
        return "capacity_conflict"
    if "allocated" in lowered:
        return "allocation_conflict"
    return "invalid_assignment"


def _validate_roster(db: Session, roster: Roster):
    # Older open conflicts are superseded so a fresh validation reflects the latest rules.
    old_open = db.scalars(select(RosterConflict).where(
        RosterConflict.roster_id == roster.id,
        RosterConflict.status == "open",
    )).all()
    for conflict in old_open:
        conflict.status = "superseded"

    assignments = db.scalars(select(RosterAssignment).where(
        RosterAssignment.roster_id == roster.id,
        RosterAssignment.status == "assigned",
    ).order_by(RosterAssignment.assignment_date, RosterAssignment.id)).all()

    assignment_issue_count = 0
    bulk_issues = batch_assignment_issues(db, roster, assignments)
    invalid_assignment_ids = {assignment.id for assignment, _message in bulk_issues}
    for assignment, message in bulk_issues:
        _add_conflict(db, roster.id, _conflict_type(message), message, assignment.id, assignment.employee_id)
        assignment_issue_count += 1

    coverage_gap_count = 0
    overstaffing_count = 0
    active_rules = db.scalars(select(StaffingRule).where(
        StaffingRule.is_active.is_(True),
    ).order_by(StaffingRule.brand_id, StaffingRule.process_id, StaffingRule.day_of_week)).all()
    calendar_rows = db.scalars(select(OperatingCalendar).where(
        OperatingCalendar.calendar_date >= roster.start_date,
        OperatingCalendar.calendar_date <= roster.end_date,
    )).all()
    calendar_map = {(row.brand_id, row.calendar_date): row for row in calendar_rows}
    from app.models.public_holiday import PublicHoliday
    holiday_rows = db.scalars(select(PublicHoliday).where(
        PublicHoliday.holiday_date >= roster.start_date,
        PublicHoliday.holiday_date <= roster.end_date,
    )).all()
    global_holidays = {h.holiday_date for h in holiday_rows if h.brand_id is None}
    brand_holidays = {(h.brand_id, h.holiday_date) for h in holiday_rows if h.brand_id is not None}
    coverage_query = select(
        RosterAssignment.brand_id,
        RosterAssignment.process_id,
        RosterAssignment.assignment_date,
        func.count(RosterAssignment.id),
    ).where(
        RosterAssignment.roster_id == roster.id,
        RosterAssignment.status == "assigned",
    )
    # An assignment that violates a hard constraint (for example, the employee
    # became unavailable after generation) must not be counted as valid coverage.
    # This makes a post-generation availability/leave change surface as both an
    # assignment conflict and, when no backup is assigned, a coverage gap.
    if invalid_assignment_ids:
        coverage_query = coverage_query.where(~RosterAssignment.id.in_(invalid_assignment_ids))
    count_rows = db.execute(
        coverage_query.group_by(
            RosterAssignment.brand_id,
            RosterAssignment.process_id,
            RosterAssignment.assignment_date,
        )
    ).all()
    coverage_counts = {(r[0], r[1], r[2]): r[3] for r in count_rows}
    brand_names = {b.id: b.name for b in db.scalars(select(Brand)).all()}
    process_names = {p.id: p.name for p in db.scalars(select(Process)).all()}
    current_date = roster.start_date
    while current_date <= roster.end_date:
        for rule in active_rules:
            if rule.day_of_week != current_date.weekday() or not rule.is_operating:
                continue
            calendar = calendar_map.get((rule.brand_id, current_date))
            if calendar is not None:
                if not calendar.is_operating:
                    continue
            else:
                if current_date.weekday() == 6 and not rule.works_on_sundays:
                    continue
                if (current_date in global_holidays or (rule.brand_id, current_date) in brand_holidays) and not rule.works_on_public_holidays:
                    continue
            count = coverage_counts.get((rule.brand_id, rule.process_id, current_date), 0)
            if count < rule.minimum_employees:
                description = (
                    f"Coverage gap on {current_date.isoformat()} for {brand_names.get(rule.brand_id, rule.brand_id)} / "
                    f"{process_names.get(rule.process_id, rule.process_id)}: required {rule.minimum_employees}, assigned {count}."
                )
                _add_conflict(db, roster.id, "coverage_gap", description)
                coverage_gap_count += 1
            if rule.maximum_employees is not None and count > rule.maximum_employees:
                description = (
                    f"Overstaffing on {current_date.isoformat()} for {brand_names.get(rule.brand_id, rule.brand_id)} / "
                    f"{process_names.get(rule.process_id, rule.process_id)}: maximum {rule.maximum_employees}, assigned {count}."
                )
                _add_conflict(db, roster.id, "overstaffing", description, severity="error")
                overstaffing_count += 1
        current_date += timedelta(days=1)

    db.commit()
    conflicts = db.scalars(select(RosterConflict).where(
        RosterConflict.roster_id == roster.id,
        RosterConflict.status == "open",
    ).order_by(RosterConflict.severity.desc(), RosterConflict.id)).all()
    return {
        "assignments_checked": len(assignments),
        "assignment_issues": assignment_issue_count,
        "coverage_gaps": coverage_gap_count,
        "overstaffing_issues": overstaffing_count,
        "open_conflicts": len(conflicts),
        "publish_ready": len(conflicts) == 0,
        "conflicts": [
            {"id": c.id, "type": c.conflict_type, "severity": c.severity, "description": c.description}
            for c in conflicts
        ],
    }


@router.post("/{roster_id}/validate")
def validate_roster(roster_id: int, db: Session = Depends(get_db)):
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise HTTPException(404, "Roster not found.")
    if roster.status != "draft":
        raise HTTPException(400, "Only draft rosters can be revalidated.")
    return _validate_roster(db, roster)


@router.get("/{roster_id}/conflicts")
def list_roster_conflicts(roster_id: int, include_resolved: bool = True, db: Session = Depends(get_db)):
    if db.get(Roster, roster_id) is None:
        raise HTTPException(404, "Roster not found.")
    query = select(RosterConflict).where(RosterConflict.roster_id == roster_id).order_by(RosterConflict.id)
    if not include_resolved:
        query = query.where(RosterConflict.status == "open")
    return db.scalars(query).all()


@router.patch("/conflicts/{conflict_id}/resolve")
def resolve_conflict(conflict_id: int, data: ConflictResolution, db: Session = Depends(get_db)):
    conflict = db.get(RosterConflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "Roster conflict not found.")
    if data.resolved_by is not None:
        reviewer = db.get(Employee, data.resolved_by)
        if reviewer is None or not reviewer.is_active:
            raise HTTPException(404, "Active resolving employee not found.")
    conflict.status = "resolved"
    conflict.resolution_notes = data.resolution_notes
    conflict.resolved_by = data.resolved_by
    conflict.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conflict)
    return conflict


@router.post("/{roster_id}/publish")
def publish_roster(roster_id: int, db: Session = Depends(get_db)):
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise HTTPException(404, "Roster not found.")
    if roster.status != "draft":
        raise HTTPException(400, "Only draft rosters can be published.")
    validation = _validate_roster(db, roster)
    if not validation["publish_ready"]:
        raise HTTPException(status_code=409, detail={
            "message": "Roster cannot be published until all conflicts are resolved.",
            "validation": validation,
        })
    roster.status = "published"
    roster.published_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(roster)
    return {"message": "Roster published successfully.", "roster_id": roster.id, "status": roster.status, "published_at": roster.published_at}


def _schedule_rows(db: Session, roster_id: int, brand_id: int | None = None, process_id: int | None = None,
                   employee_id: int | None = None):
    query = (
        select(RosterAssignment, Employee, Brand, Process)
        .join(Employee, Employee.id == RosterAssignment.employee_id)
        .join(Brand, Brand.id == RosterAssignment.brand_id)
        .join(Process, Process.id == RosterAssignment.process_id)
        .where(RosterAssignment.roster_id == roster_id)
        .order_by(RosterAssignment.assignment_date, RosterAssignment.start_time, Employee.full_name)
    )
    if brand_id is not None:
        query = query.where(RosterAssignment.brand_id == brand_id)
    if process_id is not None:
        query = query.where(RosterAssignment.process_id == process_id)
    if employee_id is not None:
        query = query.where(RosterAssignment.employee_id == employee_id)
    records = db.execute(query).all()
    result = []
    for a, e, b, p in records:
        pod_rows = db.execute(
            select(Pod.id, Pod.name)
            .join(employee_pods, employee_pods.c.pod_id == Pod.id)
            .where(employee_pods.c.employee_id == e.id, employee_pods.c.is_active.is_(True))
        ).all()
        result.append({
            "assignment_id": a.id,
            "date": a.assignment_date,
            "start_time": a.start_time,
            "end_time": a.end_time,
            "status": a.status,
            "employee": {"id": e.id, "code": e.employee_code, "name": e.full_name},
            "brand": {"id": b.id, "name": b.name},
            "process": {"id": p.id, "code": p.code, "name": p.name},
            "pods": [{"id": row.id, "name": row.name} for row in pod_rows],
        })
    return result


def _group_rows(rows, key_getter):
    groups = defaultdict(list)
    labels = {}
    for row in rows:
        key, label = key_getter(row)
        groups[key].append(row)
        labels[key] = label
    return [{"id": key, "name": labels[key], "assignments": groups[key]} for key in sorted(groups, key=lambda value: str(labels[value]).lower())]


@router.get("/{roster_id}/views/company")
def company_roster_view(roster_id: int, db: Session = Depends(get_db)):
    if db.get(Roster, roster_id) is None:
        raise HTTPException(404, "Roster not found.")
    return {"view": "company", "roster_id": roster_id, "assignments": _schedule_rows(db, roster_id)}


@router.get("/{roster_id}/views/pods")
def pod_roster_view(roster_id: int, db: Session = Depends(get_db)):
    if db.get(Roster, roster_id) is None:
        raise HTTPException(404, "Roster not found.")
    rows = _schedule_rows(db, roster_id)
    groups = defaultdict(list)
    labels = {}
    for row in rows:
        for pod in row["pods"]:
            groups[pod["id"]].append(row)
            labels[pod["id"]] = pod["name"]
    return {"view": "pods", "roster_id": roster_id, "groups": [
        {"id": key, "name": labels[key], "assignments": groups[key]} for key in sorted(groups)
    ]}


@router.get("/{roster_id}/views/brands")
def brand_roster_view(roster_id: int, db: Session = Depends(get_db)):
    if db.get(Roster, roster_id) is None:
        raise HTTPException(404, "Roster not found.")
    rows = _schedule_rows(db, roster_id)
    return {"view": "brands", "roster_id": roster_id,
            "groups": _group_rows(rows, lambda r: (r["brand"]["id"], r["brand"]["name"]))}


@router.get("/{roster_id}/views/processes")
def process_roster_view(roster_id: int, db: Session = Depends(get_db)):
    if db.get(Roster, roster_id) is None:
        raise HTTPException(404, "Roster not found.")
    rows = _schedule_rows(db, roster_id)
    return {"view": "processes", "roster_id": roster_id,
            "groups": _group_rows(rows, lambda r: (r["process"]["id"], r["process"]["name"]))}


@router.get("/{roster_id}/views/employees")
def employee_roster_view(roster_id: int, employee_id: int | None = None, db: Session = Depends(get_db)):
    if db.get(Roster, roster_id) is None:
        raise HTTPException(404, "Roster not found.")
    rows = _schedule_rows(db, roster_id, employee_id=employee_id)
    return {"view": "employees", "roster_id": roster_id,
            "groups": _group_rows(rows, lambda r: (r["employee"]["id"], r["employee"]["name"]))}


@router.get("/{roster_id}/export.csv")
def export_roster_csv(roster_id: int, db: Session = Depends(get_db)):
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise HTTPException(404, "Roster not found.")
    rows = _schedule_rows(db, roster_id)
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(["Date", "Employee Code", "Employee", "Brand", "Process", "Start", "End", "Status", "Pods"])
    for row in rows:
        writer.writerow([
            row["date"], row["employee"]["code"], row["employee"]["name"],
            row["brand"]["name"], row["process"]["name"], row["start_time"],
            row["end_time"], row["status"], ", ".join(p["name"] for p in row["pods"]),
        ])
    stream.seek(0)
    filename = f"roster_{roster_id}.csv"
    return StreamingResponse(iter([stream.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})

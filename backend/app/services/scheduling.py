from __future__ import annotations

from datetime import date, datetime, time, timedelta
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import and_, or_, select, func
from sqlalchemy.orm import Session

from app.models.associations import (
    brand_processes,
    employee_pods,
    employee_processes,
    employee_brand_processes,
)
from app.models.brand import Brand
from app.models.employee import Employee
from app.models.employee_availability import EmployeeAvailability
from app.models.employee_leave import EmployeeLeave
from app.models.employee_weekly_off import EmployeeWeeklyOff
from app.models.operating_calendar import OperatingCalendar
from app.models.process import Process
from app.models.public_holiday import PublicHoliday
from app.models.roster import Roster
from app.models.roster_assignment import RosterAssignment
from app.models.staffing_rule import StaffingRule


def get_staffing_rule(db: Session, brand_id: int, process_id: int, on_date: date):
    return db.scalar(
        select(StaffingRule).where(
            StaffingRule.brand_id == brand_id,
            StaffingRule.process_id == process_id,
            StaffingRule.day_of_week == on_date.weekday(),
            StaffingRule.is_active.is_(True),
        )
    )


def get_calendar_entry(db: Session, brand_id: int, on_date: date):
    return db.scalar(
        select(OperatingCalendar).where(
            OperatingCalendar.brand_id == brand_id,
            OperatingCalendar.calendar_date == on_date,
        )
    )


def is_public_holiday(db: Session, brand_id: int, on_date: date) -> bool:
    return db.scalar(
        select(PublicHoliday.id).where(
            PublicHoliday.holiday_date == on_date,
            or_(PublicHoliday.brand_id.is_(None), PublicHoliday.brand_id == brand_id),
        ).limit(1)
    ) is not None


def is_process_operating(db: Session, brand_id: int, process_id: int, on_date: date) -> tuple[bool, str | None]:
    """Resolve brand calendar + process rules. An explicit brand-date entry overrides Sunday/holiday defaults."""
    brand = db.get(Brand, brand_id)
    process = db.get(Process, process_id)
    if brand is None or not brand.is_active or process is None or not process.is_active:
        return False, "Brand or process is inactive."

    rule = get_staffing_rule(db, brand_id, process_id, on_date)
    if rule is not None and not rule.is_operating:
        return False, "The process is configured as non-operating on this weekday."

    calendar = get_calendar_entry(db, brand_id, on_date)
    if calendar is not None:
        if not calendar.is_operating:
            return False, calendar.exception_reason or "The brand is closed on this date."
        return True, None

    if on_date.weekday() == 6 and not (rule and rule.works_on_sundays):
        return False, "Sunday operations are not enabled for this brand-process."
    if is_public_holiday(db, brand_id, on_date) and not (rule and rule.works_on_public_holidays):
        return False, "Public-holiday operations are not enabled for this brand-process."
    return True, None


def employee_is_allocated(db: Session, employee_id: int, brand_id: int, process_id: int) -> bool:
    brand_process = db.execute(
        select(brand_processes).where(
            brand_processes.c.brand_id == brand_id,
            brand_processes.c.process_id == process_id,
        )
    ).first()
    if not brand_process:
        return False

    employee_process = db.execute(
        select(employee_processes).where(
            employee_processes.c.employee_id == employee_id,
            employee_processes.c.process_id == process_id,
        )
    ).first()
    if not employee_process:
        return False

    direct_allocation = db.execute(
        select(employee_brand_processes).where(
            employee_brand_processes.c.employee_id == employee_id,
            employee_brand_processes.c.brand_id == brand_id,
            employee_brand_processes.c.process_id == process_id,
            employee_brand_processes.c.is_active.is_(True),
        )
    ).first()
    if not direct_allocation:
        return False

    active_pod = db.execute(select(employee_pods).where(
        employee_pods.c.employee_id == employee_id,
        employee_pods.c.is_active.is_(True),
    ).limit(1)).first()
    return active_pod is not None


def _availability_errors(db: Session, employee_id: int, on_date: date, start_time: time, end_time: time) -> list[str]:
    matching = db.scalars(
        select(EmployeeAvailability).where(
            EmployeeAvailability.employee_id == employee_id,
            or_(
                EmployeeAvailability.specific_date == on_date,
                EmployeeAvailability.day_of_week == on_date.weekday(),
            ),
        )
    ).all()
    date_rules = [r for r in matching if r.specific_date == on_date]
    rules = date_rules or [r for r in matching if r.day_of_week == on_date.weekday()]
    if not rules:
        return []  # no configured availability means generally available

    overlapping_unavailable = []
    for rule in rules:
        if rule.is_available:
            continue
        if rule.start_time is None or rule.end_time is None:
            overlapping_unavailable.append(rule)
        elif rule.start_time < end_time and rule.end_time > start_time:
            overlapping_unavailable.append(rule)
    if overlapping_unavailable:
        return ["Employee has an unavailable period overlapping this shift."]

    available_rules = [r for r in rules if r.is_available]
    if not available_rules:
        return ["No availability window is configured for the employee on this date."]

    fully_covered = any(
        (r.start_time is None and r.end_time is None)
        or (r.start_time is not None and r.end_time is not None and r.start_time <= start_time and r.end_time >= end_time)
        for r in available_rules
    )
    if not fully_covered:
        return ["The requested shift is outside the employee's configured availability."]
    return []


def _weekly_assignment_metrics(db: Session, employee_id: int, on_date: date, proposed_start: time, proposed_end: time, exclude_id: int | None = None):
    week_start = on_date - timedelta(days=on_date.weekday())
    week_end = week_start + timedelta(days=6)
    weekly_query = select(RosterAssignment).where(
        RosterAssignment.employee_id == employee_id,
        RosterAssignment.assignment_date >= week_start,
        RosterAssignment.assignment_date <= week_end,
        RosterAssignment.status == "assigned",
    )
    if exclude_id is not None:
        weekly_query = weekly_query.where(RosterAssignment.id != exclude_id)
    existing = db.scalars(weekly_query).all()
    work_dates = {a.assignment_date for a in existing}
    work_dates.add(on_date)

    # Deduplicate identical intervals. One dedicated employee may cover multiple
    # processes of the same brand during the same shift; those are one work block.
    intervals: dict[date, set[tuple[time, time]]] = {}
    for a in existing:
        intervals.setdefault(a.assignment_date, set()).add((a.start_time, a.end_time))
    intervals.setdefault(on_date, set()).add((proposed_start, proposed_end))

    total_seconds = 0
    for day_intervals in intervals.values():
        ordered = sorted(day_intervals)
        merged: list[list[time]] = []
        for start, end in ordered:
            if not merged or start > merged[-1][1]:
                merged.append([start, end])
            elif end > merged[-1][1]:
                merged[-1][1] = end
        for start, end in merged:
            start_dt = datetime.combine(on_date, start)
            # The combined date is only used for duration, each interval is same-day.
            end_dt = datetime.combine(on_date, end)
            total_seconds += (end_dt - start_dt).total_seconds()
    return len(work_dates), Decimal(str(total_seconds / 3600))


def assignment_issues(db: Session, data, exclude_id: int | None = None) -> list[str]:
    issues: list[str] = []
    roster = db.get(Roster, data.roster_id)
    if roster is None:
        issues.append("Roster not found.")
        return issues
    if roster.status != "draft":
        issues.append("Assignments can only be changed in draft rosters.")
    if not roster.start_date <= data.assignment_date <= roster.end_date:
        issues.append("Assignment date must fall within the roster date range.")

    employee = db.get(Employee, data.employee_id)
    if employee is None or not employee.is_active:
        issues.append("Active employee not found.")
        return issues
    brand = db.get(Brand, data.brand_id)
    process = db.get(Process, data.process_id)
    if brand is None or not brand.is_active:
        issues.append("Active brand not found.")
    if process is None or not process.is_active:
        issues.append("Active process not found.")
    if brand is None or process is None:
        return issues

    if employee.employment_start_date and data.assignment_date < employee.employment_start_date:
        issues.append("Employee is not yet employed on this assignment date.")
    if employee.employment_end_date and data.assignment_date > employee.employment_end_date:
        issues.append("Employee employment has ended before this assignment date.")

    if not employee_is_allocated(db, data.employee_id, data.brand_id, data.process_id):
        issues.append("Employee is not allocated to this brand-process through an active pod and process eligibility.")

    operating, operating_reason = is_process_operating(db, data.brand_id, data.process_id, data.assignment_date)
    if not operating:
        issues.append(operating_reason or "Brand-process is not operating on this date.")

    calendar = get_calendar_entry(db, data.brand_id, data.assignment_date)
    if calendar and calendar.is_operating and calendar.start_time and calendar.end_time:
        try:
            opens = time.fromisoformat(calendar.start_time)
            closes = time.fromisoformat(calendar.end_time)
            if data.start_time < opens or data.end_time > closes:
                issues.append("Assignment is outside the brand's operating hours.")
        except ValueError:
            issues.append("Brand operating calendar contains an invalid time format.")

    weekday_off = db.scalar(
        select(EmployeeWeeklyOff.id).where(
            EmployeeWeeklyOff.employee_id == data.employee_id,
            EmployeeWeeklyOff.day_of_week == data.assignment_date.weekday(),
            EmployeeWeeklyOff.effective_from <= data.assignment_date,
            or_(EmployeeWeeklyOff.effective_until.is_(None), EmployeeWeeklyOff.effective_until >= data.assignment_date),
        ).limit(1)
    )
    if weekday_off is not None:
        issues.append("Employee has a weekly off on this date.")

    approved_leave = db.scalar(
        select(EmployeeLeave.id).where(
            EmployeeLeave.employee_id == data.employee_id,
            EmployeeLeave.status == "approved",
            EmployeeLeave.start_date <= data.assignment_date,
            EmployeeLeave.end_date >= data.assignment_date,
        ).limit(1)
    )
    if approved_leave is not None:
        issues.append("Employee has approved leave or an approved comp-off on this date.")

    issues.extend(_availability_errors(db, data.employee_id, data.assignment_date, data.start_time, data.end_time))

    overlap_query = select(RosterAssignment).where(
        RosterAssignment.employee_id == data.employee_id,
        RosterAssignment.assignment_date == data.assignment_date,
        RosterAssignment.status == "assigned",
        RosterAssignment.start_time < data.end_time,
        RosterAssignment.end_time > data.start_time,
    )
    if exclude_id is not None:
        overlap_query = overlap_query.where(RosterAssignment.id != exclude_id)
    overlaps = db.scalars(overlap_query).all()
    for other in overlaps:
        # Same exact shift for a different process of the same brand represents
        # one employee owning several process queues during one shift, not a second shift.
        shared_brand_shift = (
            other.brand_id == data.brand_id
            and other.process_id != data.process_id
            and other.start_time == data.start_time
            and other.end_time == data.end_time
        )
        if not shared_brand_shift:
            issues.append(f"Employee has an overlapping assignment (assignment ID {other.id}).")
            break

    rule = get_staffing_rule(db, data.brand_id, data.process_id, data.assignment_date)
    if rule and rule.maximum_employees is not None and data.status == "assigned":
        count_query = select(func.count(RosterAssignment.id)).where(
            RosterAssignment.brand_id == data.brand_id,
            RosterAssignment.process_id == data.process_id,
            RosterAssignment.assignment_date == data.assignment_date,
            RosterAssignment.status == "assigned",
        )
        if exclude_id is not None:
            count_query = count_query.where(RosterAssignment.id != exclude_id)
        if (db.scalar(count_query) or 0) >= rule.maximum_employees:
            issues.append("Maximum staffing level for this brand-process has already been reached.")

    days, hours = _weekly_assignment_metrics(db, data.employee_id, data.assignment_date, data.start_time, data.end_time, exclude_id=exclude_id)
    if employee.max_days_per_week is not None and days > employee.max_days_per_week:
        issues.append(f"Employee would exceed the weekly limit of {employee.max_days_per_week} working days.")
    if employee.max_hours_per_week is not None and hours > employee.max_hours_per_week:
        issues.append(f"Employee would exceed the weekly limit of {employee.max_hours_per_week} working hours.")
    return list(dict.fromkeys(issues))


def batch_assignment_issues(db: Session, roster: Roster, assignments: list[RosterAssignment]):
    """Validate many roster rows with bulk-loaded reference data to keep monthly validation fast."""
    if not assignments:
        return []
    employee_ids = {a.employee_id for a in assignments}
    brand_ids = {a.brand_id for a in assignments}
    process_ids = {a.process_id for a in assignments}
    start_date = roster.start_date
    end_date = roster.end_date
    query_start = start_date - timedelta(days=6)
    query_end = end_date + timedelta(days=6)

    employees = {e.id: e for e in db.scalars(select(Employee).where(Employee.id.in_(employee_ids))).all()}
    brands = {b.id: b for b in db.scalars(select(Brand).where(Brand.id.in_(brand_ids))).all()}
    processes = {p.id: p for p in db.scalars(select(Process).where(Process.id.in_(process_ids))).all()}

    bp_rows = db.execute(select(brand_processes).where(
        brand_processes.c.brand_id.in_(brand_ids), brand_processes.c.process_id.in_(process_ids)
    )).all()
    bp_set = {(r.brand_id, r.process_id) for r in bp_rows}
    ep_rows = db.execute(select(employee_processes).where(
        employee_processes.c.employee_id.in_(employee_ids), employee_processes.c.process_id.in_(process_ids)
    )).all()
    ep_set = {(r.employee_id, r.process_id) for r in ep_rows}
    ebp_rows = db.execute(select(employee_brand_processes).where(
        employee_brand_processes.c.employee_id.in_(employee_ids),
        employee_brand_processes.c.brand_id.in_(brand_ids),
        employee_brand_processes.c.process_id.in_(process_ids),
        employee_brand_processes.c.is_active.is_(True),
    )).all()
    ebp_set = {(r.employee_id, r.brand_id, r.process_id) for r in ebp_rows}
    pod_rows = db.execute(select(employee_pods).where(
        employee_pods.c.employee_id.in_(employee_ids), employee_pods.c.is_active.is_(True)
    )).all()
    pod_employee_set = {r.employee_id for r in pod_rows}

    weekly_offs = db.scalars(select(EmployeeWeeklyOff).where(
        EmployeeWeeklyOff.employee_id.in_(employee_ids),
        EmployeeWeeklyOff.effective_from <= end_date,
        or_(EmployeeWeeklyOff.effective_until.is_(None), EmployeeWeeklyOff.effective_until >= start_date),
    )).all()
    leaves = db.scalars(select(EmployeeLeave).where(
        EmployeeLeave.employee_id.in_(employee_ids),
        EmployeeLeave.status == "approved",
        EmployeeLeave.start_date <= end_date,
        EmployeeLeave.end_date >= start_date,
    )).all()
    availability_rows = db.scalars(select(EmployeeAvailability).where(
        EmployeeAvailability.employee_id.in_(employee_ids)
    )).all()
    availability_by_employee: dict[int, list[EmployeeAvailability]] = defaultdict(list)
    for row in availability_rows:
        availability_by_employee[row.employee_id].append(row)

    calendars = db.scalars(select(OperatingCalendar).where(
        OperatingCalendar.brand_id.in_(brand_ids),
        OperatingCalendar.calendar_date >= start_date,
        OperatingCalendar.calendar_date <= end_date,
    )).all()
    calendar_map = {(row.brand_id, row.calendar_date): row for row in calendars}
    holidays = db.scalars(select(PublicHoliday).where(
        PublicHoliday.holiday_date >= start_date,
        PublicHoliday.holiday_date <= end_date,
        or_(PublicHoliday.brand_id.is_(None), PublicHoliday.brand_id.in_(brand_ids)),
    )).all()
    global_holidays = {h.holiday_date for h in holidays if h.brand_id is None}
    brand_holidays = {(h.brand_id, h.holiday_date) for h in holidays if h.brand_id is not None}
    rules = db.scalars(select(StaffingRule).where(
        StaffingRule.brand_id.in_(brand_ids),
        StaffingRule.process_id.in_(process_ids),
        StaffingRule.is_active.is_(True),
    )).all()
    rule_map = {(r.brand_id, r.process_id, r.day_of_week): r for r in rules}

    # Include assignments from other rosters in overlap and weekly-limit checks.
    all_employee_assignments = db.scalars(select(RosterAssignment).where(
        RosterAssignment.employee_id.in_(employee_ids),
        RosterAssignment.assignment_date >= query_start,
        RosterAssignment.assignment_date <= query_end,
        RosterAssignment.status == "assigned",
    )).all()
    by_employee_date: dict[tuple[int, date], list[RosterAssignment]] = defaultdict(list)
    by_employee_week: dict[tuple[int, date], list[RosterAssignment]] = defaultdict(list)
    for row in all_employee_assignments:
        by_employee_date[(row.employee_id, row.assignment_date)].append(row)
        week_start = row.assignment_date - timedelta(days=row.assignment_date.weekday())
        by_employee_week[(row.employee_id, week_start)].append(row)

    weekly_metrics: dict[tuple[int, date], tuple[int, Decimal]] = {}
    for key, rows in by_employee_week.items():
        work_dates = {r.assignment_date for r in rows}
        intervals_by_date: dict[date, set[tuple[time, time]]] = defaultdict(set)
        for row in rows:
            intervals_by_date[row.assignment_date].add((row.start_time, row.end_time))
        total_seconds = 0
        for on_day, intervals in intervals_by_date.items():
            cursor = None
            for start, end in sorted(intervals):
                if cursor is None or start > cursor:
                    total_seconds += (datetime.combine(on_day, end) - datetime.combine(on_day, start)).total_seconds()
                    cursor = end
                elif end > cursor:
                    total_seconds += (datetime.combine(on_day, end) - datetime.combine(on_day, cursor)).total_seconds()
                    cursor = end
        weekly_metrics[key] = (len(work_dates), Decimal(str(total_seconds / 3600)))

    roster_staffing_counts: dict[tuple[int, int, date], int] = defaultdict(int)
    for row in assignments:
        if row.status == "assigned":
            roster_staffing_counts[(row.brand_id, row.process_id, row.assignment_date)] += 1

    issues: list[tuple[RosterAssignment, str]] = []
    for assignment in assignments:
        employee = employees.get(assignment.employee_id)
        brand = brands.get(assignment.brand_id)
        process = processes.get(assignment.process_id)
        if roster.status != "draft":
            issues.append((assignment, "Assignments can only be validated in a draft roster."))
            continue
        if not roster.start_date <= assignment.assignment_date <= roster.end_date:
            issues.append((assignment, "Assignment date is outside the roster date range."))
        if employee is None or not employee.is_active:
            issues.append((assignment, "Active employee not found."))
            continue
        if brand is None or not brand.is_active:
            issues.append((assignment, "Active brand not found."))
        if process is None or not process.is_active:
            issues.append((assignment, "Active process not found."))
        if employee.employment_start_date and assignment.assignment_date < employee.employment_start_date:
            issues.append((assignment, "Employee is not yet employed on this assignment date."))
        if employee.employment_end_date and assignment.assignment_date > employee.employment_end_date:
            issues.append((assignment, "Employee employment has ended before this assignment date."))
        if (assignment.brand_id, assignment.process_id) not in bp_set:
            issues.append((assignment, "Brand-process allocation is missing."))
        if (assignment.employee_id, assignment.process_id) not in ep_set:
            issues.append((assignment, "Employee process eligibility is missing."))
        if (assignment.employee_id, assignment.brand_id, assignment.process_id) not in ebp_set:
            issues.append((assignment, "Employee is not directly allocated to this brand-process."))
        if assignment.employee_id not in pod_employee_set:
            issues.append((assignment, "Employee is not a member of an active pod."))

        rule = rule_map.get((assignment.brand_id, assignment.process_id, assignment.assignment_date.weekday()))
        calendar = calendar_map.get((assignment.brand_id, assignment.assignment_date))
        if rule is not None and not rule.is_operating:
            issues.append((assignment, "The process is configured as non-operating on this weekday."))
        elif calendar is not None and not calendar.is_operating:
            issues.append((assignment, calendar.exception_reason or "The brand is closed on this date."))
        elif calendar is None:
            if assignment.assignment_date.weekday() == 6 and not (rule and rule.works_on_sundays):
                issues.append((assignment, "Sunday operations are not enabled for this brand-process."))
            if (assignment.assignment_date in global_holidays or (assignment.brand_id, assignment.assignment_date) in brand_holidays) and not (rule and rule.works_on_public_holidays):
                issues.append((assignment, "Public-holiday operations are not enabled for this brand-process."))
        if calendar and calendar.is_operating and calendar.start_time and calendar.end_time:
            try:
                opens, closes = time.fromisoformat(calendar.start_time), time.fromisoformat(calendar.end_time)
                if assignment.start_time < opens or assignment.end_time > closes:
                    issues.append((assignment, "Assignment is outside the brand's operating hours."))
            except ValueError:
                issues.append((assignment, "Brand operating calendar contains an invalid time format."))

        for off in weekly_offs:
            if off.employee_id == assignment.employee_id and off.day_of_week == assignment.assignment_date.weekday() and off.effective_from <= assignment.assignment_date and (off.effective_until is None or off.effective_until >= assignment.assignment_date):
                issues.append((assignment, "Employee has a weekly off on this date."))
                break
        for leave in leaves:
            if leave.employee_id == assignment.employee_id and leave.start_date <= assignment.assignment_date <= leave.end_date:
                issues.append((assignment, "Employee has approved leave or an approved comp-off on this date."))
                break

        avail = availability_by_employee.get(assignment.employee_id, [])
        date_rules = [r for r in avail if r.specific_date == assignment.assignment_date]
        day_rules = [r for r in avail if r.day_of_week == assignment.assignment_date.weekday()]
        effective_rules = date_rules or day_rules
        if effective_rules:
            blocked = any(
                not r.is_available and (
                    r.start_time is None or r.end_time is None
                    or (r.start_time < assignment.end_time and r.end_time > assignment.start_time)
                )
                for r in effective_rules
            )
            if blocked:
                issues.append((assignment, "Employee has an unavailable period overlapping this shift."))
            else:
                available_rules = [r for r in effective_rules if r.is_available]
                fully_covered = any(
                    (r.start_time is None and r.end_time is None)
                    or (r.start_time is not None and r.end_time is not None and r.start_time <= assignment.start_time and r.end_time >= assignment.end_time)
                    for r in available_rules
                )
                if not fully_covered:
                    issues.append((assignment, "The requested shift is outside the employee's configured availability."))

        for other in by_employee_date.get((assignment.employee_id, assignment.assignment_date), []):
            if other.id == assignment.id:
                continue
            if other.start_time >= assignment.end_time or other.end_time <= assignment.start_time:
                continue
            shared_brand_shift = (
                other.brand_id == assignment.brand_id
                and other.process_id != assignment.process_id
                and other.start_time == assignment.start_time
                and other.end_time == assignment.end_time
            )
            if shared_brand_shift:
                continue
            if other.roster_id == roster.id and other.id < assignment.id:
                continue
            issues.append((assignment, f"Employee has an overlapping assignment (assignment ID {other.id})."))
            break

        week_start = assignment.assignment_date - timedelta(days=assignment.assignment_date.weekday())
        days, hours = weekly_metrics.get((assignment.employee_id, week_start), (0, Decimal("0")))
        if employee.max_days_per_week is not None and days > employee.max_days_per_week:
            issues.append((assignment, f"Employee exceeds the weekly limit of {employee.max_days_per_week} working days."))
        if employee.max_hours_per_week is not None and hours > employee.max_hours_per_week:
            issues.append((assignment, f"Employee exceeds the weekly limit of {employee.max_hours_per_week} working hours."))

        rule_max = rule.maximum_employees if rule else None
        if rule_max is not None and roster_staffing_counts[(assignment.brand_id, assignment.process_id, assignment.assignment_date)] > rule_max:
            issues.append((assignment, "Maximum staffing level for this brand-process has been exceeded."))

    return issues

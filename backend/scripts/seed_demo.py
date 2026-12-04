"""Seed fictional assessment data (30 employees, 25 brands, 5 pods).

Run from backend after `alembic upgrade head`:
    python -m scripts.seed_demo
The script is safe to run repeatedly; records are found by their unique codes/names.
"""
from datetime import date, time
from decimal import Decimal

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.employee import Employee
from app.models.brand import Brand
from app.models.process import Process
from app.models.pod import Pod
from app.models.staffing_rule import StaffingRule
from app.models.employee_weekly_off import EmployeeWeeklyOff
from app.models.employee_leave import EmployeeLeave
from app.models.employee_availability import EmployeeAvailability
from app.models.operating_calendar import OperatingCalendar
from app.models.public_holiday import PublicHoliday
from app.models.associations import (
    employee_pods, employee_processes, brand_processes,
    pod_brand_processes, employee_brand_processes,
)

NAMES = [
    "Aarav Mehta", "Ishita Shah", "Vivaan Patil", "Anaya Kulkarni", "Aditya Nair",
    "Diya Deshmukh", "Arjun Rao", "Sara Khan", "Reyansh Joshi", "Aditi Iyer",
    "Kabir Shah", "Myra Kulkarni", "Atharv Naik", "Kiara Mehta", "Rohan Pillai",
    "Saanvi Rao", "Vihaan Gupta", "Tara Nair", "Dev Malhotra", "Ira Shah",
    "Neil Patil", "Mira Desai", "Yash Kulkarni", "Riya Nair", "Om Joshi",
    "Avni Mehta", "Krish Shah", "Navya Rao", "Dhruv Iyer", "Anika Pillai",
]


def get_or_create(db, model, filters, values):
    obj = db.scalar(select(model).filter_by(**filters))
    if obj is None:
        obj = model(**values)
        db.add(obj)
        db.flush()
    return obj


def add_link(db, table, values):
    criteria = [table.c[k] == v for k, v in values.items() if k != "is_active"]
    existing = db.execute(select(table).where(*criteria)).first()
    if existing:
        if "is_active" in values:
            db.execute(table.update().where(*criteria).values(is_active=values["is_active"]))
        return
    db.execute(table.insert().values(**values))


def main():
    db = SessionLocal()
    try:
        processes = {}
        process_data = [
            ("CS", "Customer Support", "Customer queries and service"),
            ("ACC", "Abandoned Cart Conversions", "Cart recovery operations"),
            ("NDR", "Non-Delivery Report Management", "Delivery exception management"),
            ("RET", "Retention", "Customer retention operations"),
        ]
        for code, name, description in process_data:
            processes[code] = get_or_create(db, Process, {"code": code}, {"code": code, "name": name, "description": description})

        pods = []
        for i in range(5):
            pods.append(get_or_create(db, Pod, {"name": f"Sample Pod {i + 1:02d}"}, {"name": f"Sample Pod {i + 1:02d}", "description": f"Operational pod {i + 1}"}))

        employees = []
        for i, name in enumerate(NAMES, start=1):
            employees.append(get_or_create(
                db, Employee, {"employee_code": f"SMP{i:03d}"},
                {"employee_code": f"SMP{i:03d}", "full_name": name,
                 "email": f"sample.employee{i:03d}@example.com",
                 "employment_start_date": date(2025, 1, 1),
                 "max_hours_per_week": Decimal("45.00"), "max_days_per_week": 6, "is_active": True},
            ))

        # Assign one pod lead from each six-person pod.
        for pod_index, pod in enumerate(pods):
            if pod.lead_employee_id is None:
                pod.lead_employee_id = employees[pod_index * 6].id

        # 25 brands: 20 single-resource brands (80%); 5 multi-resource brands.
        brands = []
        for i in range(1, 26):
            brands.append(get_or_create(
                db, Brand, {"name": f"Sample D2C Brand {i:02d}"},
                {"name": f"Sample D2C Brand {i:02d}", "description": "Fictional brand for roster assessment testing", "is_active": True},
            ))

        # Six employees per pod; one active weekly off each (Sunday by default).
        for index, employee in enumerate(employees):
            pod = pods[index // 6]
            add_link(db, employee_pods, {"employee_id": employee.id, "pod_id": pod.id, "is_active": True})
            off = get_or_create(db, EmployeeWeeklyOff,
                {"employee_id": employee.id, "day_of_week": 6, "effective_from": date(2026, 1, 1)},
                {"employee_id": employee.id, "day_of_week": 6, "effective_from": date(2026, 1, 1), "effective_until": None})

        # All brands support the four configurable process types.
        for brand in brands:
            for process in processes.values():
                add_link(db, brand_processes, {"brand_id": brand.id, "process_id": process.id})

        # 20 brands: one employee handles every configured process.
        # 5 brands: two employees split the work; the final brand shares CS coverage.
        allocations = []
        for i in range(20):
            allocations.append((i, i, list(processes.keys())))
        for multi_index in range(5):
            employee_a = 20 + multi_index * 2
            employee_b = employee_a + 1
            allocations.append((employee_a, 20 + multi_index, ["CS", "ACC"]))
            allocations.append((employee_b, 20 + multi_index, ["NDR", "RET"]))
            if multi_index == 4:
                allocations[-1] = (employee_b, 20 + multi_index, ["CS", "NDR", "RET"])

        # Direct allocation + skill eligibility + pod ownership.
        brand_resource_map = {}
        for employee_index, brand_index, process_codes in allocations:
            employee = employees[employee_index]
            brand = brands[brand_index]
            pod = pods[employee_index // 6]
            for code in process_codes:
                process = processes[code]
                add_link(db, employee_processes, {"employee_id": employee.id, "process_id": process.id})
                add_link(db, employee_brand_processes, {
                    "employee_id": employee.id, "brand_id": brand.id,
                    "process_id": process.id, "is_active": True,
                })
                add_link(db, pod_brand_processes, {
                    "pod_id": pod.id, "brand_id": brand.id, "process_id": process.id,
                })
                brand_resource_map.setdefault((brand.id, process.id), []).append(employee)

        # Add two relief employees for the seeded exception scenarios. One is
        # reserved for Sunday CS; the other covers the sample leave /
        # unavailability / comp-off dates. Separate allocations prevent the
        # Sunday resource from being consumed by weekday work before the
        # exception coverage is scheduled.
        sunday_backup = get_or_create(
            db, Employee, {"employee_code": "SMP031"},
            {"employee_code": "SMP031", "full_name": "Nisha Sunday Relief",
             "email": "sample.employee031@example.com",
             "employment_start_date": date(2025, 1, 1),
             "max_hours_per_week": Decimal("45.00"), "max_days_per_week": 6, "is_active": True},
        )
        weekday_backup = get_or_create(
            db, Employee, {"employee_code": "SMP032"},
            {"employee_code": "SMP032", "full_name": "Arjun Leave Relief",
             "email": "sample.employee032@example.com",
             "employment_start_date": date(2025, 1, 1),
             "max_hours_per_week": Decimal("45.00"), "max_days_per_week": 6, "is_active": True},
        )
        backup_pod = pods[4]
        for backup_employee in (sunday_backup, weekday_backup):
            add_link(db, employee_pods, {"employee_id": backup_employee.id, "pod_id": backup_pod.id, "is_active": True})
            get_or_create(
                db, EmployeeWeeklyOff,
                {"employee_id": backup_employee.id, "day_of_week": 5, "effective_from": date(2026, 1, 1)},
                {"employee_id": backup_employee.id, "day_of_week": 5, "effective_from": date(2026, 1, 1), "effective_until": None},
            )

        # Both relief employees are unavailable on ordinary weekdays by default.
        for backup_employee in (sunday_backup, weekday_backup):
            for weekday in range(5):
                get_or_create(
                    db, EmployeeAvailability,
                    {"employee_id": backup_employee.id, "day_of_week": weekday, "specific_date": None},
                    {"employee_id": backup_employee.id, "day_of_week": weekday, "specific_date": None,
                     "start_time": None, "end_time": None, "is_available": False,
                     "reason": "Reserved for planned relief coverage"},
                )
        get_or_create(
            db, EmployeeAvailability,
            {"employee_id": sunday_backup.id, "day_of_week": 6, "specific_date": None},
            {"employee_id": sunday_backup.id, "day_of_week": 6, "specific_date": None,
             "start_time": None, "end_time": None, "is_available": True,
             "reason": "Sunday relief coverage for 365-day CS"},
        )
        get_or_create(
            db, EmployeeAvailability,
            {"employee_id": weekday_backup.id, "day_of_week": 6, "specific_date": None},
            {"employee_id": weekday_backup.id, "day_of_week": 6, "specific_date": None,
             "start_time": None, "end_time": None, "is_available": False,
             "reason": "Relief resource is scheduled on weekdays only"},
        )

        # Sunday-only relief is allocated solely to Brand 01 CS.
        add_link(db, employee_processes, {"employee_id": sunday_backup.id, "process_id": processes["CS"].id})
        add_link(db, employee_brand_processes, {
            "employee_id": sunday_backup.id, "brand_id": brands[0].id,
            "process_id": processes["CS"].id, "is_active": True,
        })
        add_link(db, pod_brand_processes, {
            "pod_id": backup_pod.id, "brand_id": brands[0].id, "process_id": processes["CS"].id,
        })
        brand_resource_map.setdefault((brands[0].id, processes["CS"].id), []).append(sunday_backup)

        # Weekday relief is available only on the four seeded exception dates.
        for relief_date in (date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 15), date(2026, 12, 18)):
            get_or_create(
                db, EmployeeAvailability,
                {"employee_id": weekday_backup.id, "specific_date": relief_date},
                {"employee_id": weekday_backup.id, "day_of_week": None, "specific_date": relief_date,
                 "start_time": None, "end_time": None, "is_available": True,
                 "reason": "Backup coverage for sample leave / unavailability scenario"},
            )
        for brand_index in (2, 4, 5):
            brand = brands[brand_index]
            for code, process in processes.items():
                add_link(db, employee_processes, {"employee_id": weekday_backup.id, "process_id": process.id})
                add_link(db, employee_brand_processes, {
                    "employee_id": weekday_backup.id, "brand_id": brand.id,
                    "process_id": process.id, "is_active": True,
                })
                add_link(db, pod_brand_processes, {
                    "pod_id": backup_pod.id, "brand_id": brand.id, "process_id": process.id,
                })
                brand_resource_map.setdefault((brand.id, process.id), []).append(weekday_backup)

        # Mon-Fri minimum staffing. Brand 01 CS is 365-day process example.
        for brand in brands:
            for code, process in processes.items():
                assigned = brand_resource_map.get((brand.id, process.id), [])
                if not assigned:
                    continue
                min_employees = 2 if brand.name.endswith("25") and code == "CS" else 1
                max_employees = min_employees if min_employees > 1 else len(assigned)
                for weekday in range(5):
                    get_or_create(db, StaffingRule,
                        {"brand_id": brand.id, "process_id": process.id, "day_of_week": weekday},
                        {"brand_id": brand.id, "process_id": process.id, "day_of_week": weekday,
                         "minimum_employees": min_employees, "maximum_employees": max_employees,
                         "is_active": True, "is_operating": True,
                         "works_on_sundays": False, "works_on_public_holidays": False})

        # A 365-day CS process, including Sundays and public holidays.
        brand_one = brands[0]
        cs = processes["CS"]
        get_or_create(db, StaffingRule,
            {"brand_id": brand_one.id, "process_id": cs.id, "day_of_week": 6},
            {"brand_id": brand_one.id, "process_id": cs.id, "day_of_week": 6,
             "minimum_employees": 1, "maximum_employees": 1, "is_active": True,
             "is_operating": True, "works_on_sundays": True, "works_on_public_holidays": True})

        # Global holiday plus a brand-specific exception demonstrating different rules.
        get_or_create(db, PublicHoliday,
            {"holiday_date": date(2026, 12, 25), "name": "Christmas", "brand_id": None},
            {"holiday_date": date(2026, 12, 25), "name": "Christmas", "brand_id": None,
             "description": "Global public holiday used for sample testing"})
        brand_two = brands[1]
        get_or_create(db, OperatingCalendar,
            {"brand_id": brand_two.id, "calendar_date": date(2026, 12, 25)},
            {"brand_id": brand_two.id, "calendar_date": date(2026, 12, 25),
             "day_of_week": 4, "is_operating": True, "start_time": "09:00:00",
             "end_time": "18:00:00", "exception_reason": "Brand operates on the public holiday"})

        # Planned leave and a date-specific unavailability example.
        get_or_create(db, EmployeeLeave,
            {"employee_id": employees[2].id, "start_date": date(2026, 12, 10), "end_date": date(2026, 12, 11), "leave_type": "Casual Leave"},
            {"employee_id": employees[2].id, "start_date": date(2026, 12, 10), "end_date": date(2026, 12, 11),
             "leave_type": "Casual Leave", "status": "approved", "reason": "Sample approved planned leave"})
        get_or_create(db, EmployeeLeave,
            {"employee_id": employees[5].id, "start_date": date(2026, 12, 18), "end_date": date(2026, 12, 18), "leave_type": "Comp-Off"},
            {"employee_id": employees[5].id, "start_date": date(2026, 12, 18), "end_date": date(2026, 12, 18),
             "leave_type": "Comp-Off", "status": "approved", "reason": "Sample approved comp-off"})
        get_or_create(db, EmployeeAvailability,
            {"employee_id": employees[4].id, "specific_date": date(2026, 12, 15)},
            {"employee_id": employees[4].id, "specific_date": date(2026, 12, 15),
             "day_of_week": None, "start_time": None, "end_time": None,
             "is_available": False, "reason": "Sample date-specific unavailability"})

        db.commit()
        print("Demo seed completed.")
        print(f"Employees: {len(employees) + 2} | Brands: {len(brands)} | Pods: {len(pods)} | Processes: {len(processes)}")
        print("Brand staffing pattern: 20/25 brands single-resource (80%); 5 brands multi-resource, plus two relief employees.")
        print("Demo month: December 2026. Dedicated relief coverage is configured for Sunday CS, leave, unavailability and comp-off examples.")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()

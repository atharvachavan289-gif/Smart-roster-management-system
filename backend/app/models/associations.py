from sqlalchemy import (
    Boolean,
    Column,
    ForeignKey,
    Integer,
    Table,
)

from app.db.base import Base


# Employees can belong to multiple operational pods.
employee_pods = Table(
    "employee_pods",
    Base.metadata,

    Column(
        "employee_id",
        Integer,
        ForeignKey("employees.id"),
        primary_key=True,
    ),

    Column(
        "pod_id",
        Integer,
        ForeignKey("pods.id"),
        primary_key=True,
    ),

    Column(
        "is_active",
        Boolean,
        default=True,
        nullable=False,
    ),
)


# Employees can be eligible for multiple processes.
employee_processes = Table(
    "employee_processes",
    Base.metadata,

    Column(
        "employee_id",
        Integer,
        ForeignKey("employees.id"),
        primary_key=True,
    ),

    Column(
        "process_id",
        Integer,
        ForeignKey("processes.id"),
        primary_key=True,
    ),
)


# A brand can support multiple processes.
brand_processes = Table(
    "brand_processes",
    Base.metadata,

    Column(
        "brand_id",
        Integer,
        ForeignKey("brands.id"),
        primary_key=True,
    ),

    Column(
        "process_id",
        Integer,
        ForeignKey("processes.id"),
        primary_key=True,
    ),
)


# Pods can handle multiple brand-process combinations.
pod_brand_processes = Table(
    "pod_brand_processes",
    Base.metadata,

    Column(
        "pod_id",
        Integer,
        ForeignKey("pods.id"),
        primary_key=True,
    ),

    Column(
        "brand_id",
        Integer,
        ForeignKey("brands.id"),
        primary_key=True,
    ),

    Column(
        "process_id",
        Integer,
        ForeignKey("processes.id"),
        primary_key=True,
    ),
)

# Direct resource allocation: an employee is explicitly assigned to a brand-process.
employee_brand_processes = Table(
    "employee_brand_processes",
    Base.metadata,
    Column("employee_id", Integer, ForeignKey("employees.id"), primary_key=True),
    Column("brand_id", Integer, ForeignKey("brands.id"), primary_key=True),
    Column("process_id", Integer, ForeignKey("processes.id"), primary_key=True),
    Column("is_active", Boolean, default=True, nullable=False),
)

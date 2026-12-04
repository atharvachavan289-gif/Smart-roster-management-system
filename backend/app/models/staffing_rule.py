from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StaffingRule(Base):
    __tablename__ = "staffing_rules"

    __table_args__ = (
        UniqueConstraint(
            "brand_id",
            "process_id",
            "day_of_week",
            name="uq_staffing_rule_brand_process_day",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True,
    )

    brand_id: Mapped[int] = mapped_column(
        ForeignKey("brands.id"),
        nullable=False,
        index=True,
    )

    process_id: Mapped[int] = mapped_column(
        ForeignKey("processes.id"),
        nullable=False,
        index=True,
    )

    # Monday = 0, Sunday = 6
    day_of_week: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    minimum_employees: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
    )

    maximum_employees: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    # Process-level operating rules. Sundays and public holidays are opt-in.
    is_operating: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    works_on_sundays: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    works_on_public_holidays: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
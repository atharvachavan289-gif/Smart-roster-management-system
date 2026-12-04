from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OperatingCalendar(Base):
    __tablename__ = "operating_calendar"

    __table_args__ = (
        UniqueConstraint(
            "brand_id",
            "calendar_date",
            name="uq_brand_operating_date",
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

    calendar_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    day_of_week: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    is_operating: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    start_time: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    end_time: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )

    exception_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
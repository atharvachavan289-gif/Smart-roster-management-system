"""add public holidays and process work rules

Revision ID: 7a6a91f2c5d4
Revises: 3d0b38fcc27e
Create Date: 2026-12-04 02:10:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "7a6a91f2c5d4"
down_revision = "3d0b38fcc27e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("staffing_rules", sa.Column("is_operating", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.add_column("staffing_rules", sa.Column("works_on_sundays", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("staffing_rules", sa.Column("works_on_public_holidays", sa.Boolean(), server_default=sa.false(), nullable=False))

    op.create_table(
        "public_holidays",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("brand_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("holiday_date", "name", "brand_id", name="uq_public_holiday_date_name_brand"),
    )
    op.create_index("ix_public_holidays_holiday_date", "public_holidays", ["holiday_date"])
    op.create_index("ix_public_holidays_brand_id", "public_holidays", ["brand_id"])


def downgrade() -> None:
    op.drop_index("ix_public_holidays_brand_id", table_name="public_holidays")
    op.drop_index("ix_public_holidays_holiday_date", table_name="public_holidays")
    op.drop_table("public_holidays")
    op.drop_column("staffing_rules", "works_on_public_holidays")
    op.drop_column("staffing_rules", "works_on_sundays")
    op.drop_column("staffing_rules", "is_operating")

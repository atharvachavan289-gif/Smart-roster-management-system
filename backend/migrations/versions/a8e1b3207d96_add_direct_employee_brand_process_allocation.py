"""add direct employee brand process allocation

Revision ID: a8e1b3207d96
Revises: 7a6a91f2c5d4
Create Date: 2026-12-04 02:20:00.000000
"""
from alembic import op
import sqlalchemy as sa

revision = "a8e1b3207d96"
down_revision = "7a6a91f2c5d4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "employee_brand_processes",
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("brand_id", sa.Integer(), nullable=False),
        sa.Column("process_id", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["brand_id"], ["brands.id"]),
        sa.ForeignKeyConstraint(["process_id"], ["processes.id"]),
        sa.PrimaryKeyConstraint("employee_id", "brand_id", "process_id"),
    )
    op.create_index("ix_employee_brand_processes_brand_id", "employee_brand_processes", ["brand_id"])
    op.create_index("ix_employee_brand_processes_process_id", "employee_brand_processes", ["process_id"])


def downgrade() -> None:
    op.drop_index("ix_employee_brand_processes_process_id", table_name="employee_brand_processes")
    op.drop_index("ix_employee_brand_processes_brand_id", table_name="employee_brand_processes")
    op.drop_table("employee_brand_processes")

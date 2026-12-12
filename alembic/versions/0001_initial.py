"""Kezdeti séma: lovak, oktatók, foglalások.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "horses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=80), nullable=False, unique=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_table(
        "instructors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "horse_id",
            sa.Integer(),
            sa.ForeignKey("horses.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "instructor_id",
            sa.Integer(),
            sa.ForeignKey("instructors.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("rider_name", sa.String(length=120), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("end_time > start_time", name="ck_bookings_time_order"),
    )
    op.create_index("ix_bookings_horse_start", "bookings", ["horse_id", "start_time"])
    op.create_index("ix_bookings_instructor_start", "bookings", ["instructor_id", "start_time"])


def downgrade() -> None:
    op.drop_index("ix_bookings_instructor_start", table_name="bookings")
    op.drop_index("ix_bookings_horse_start", table_name="bookings")
    op.drop_table("bookings")
    op.drop_table("instructors")
    op.drop_table("horses")

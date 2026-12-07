"""Absences datées des professeurs

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-07

Table ``absence`` : intervalle semi-ouvert ``[start_date start_minute, end_date
end_minute)`` d'un professeur (journée entière ``0 → 1440``), rattaché au professeur et
jamais au mois. Aucun motif ni type (NFR10). Supprimée avec le professeur.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "absence",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("start_minute", sa.Integer(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("end_minute", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "start_minute >= 0 AND start_minute < 1440 AND end_minute > 0 AND end_minute <= 1440",
            name="ck_absence_minutes_range",
        ),
        sa.CheckConstraint(
            "start_minute % 30 = 0 AND end_minute % 30 = 0", name="ck_absence_minutes_step"
        ),
        sa.CheckConstraint(
            "end_date > start_date OR (end_date = start_date AND end_minute > start_minute)",
            name="ck_absence_end_after_start",
        ),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_absence_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"],
            ["teacher.id"],
            name="fk_absence_teacher_id_teacher",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_absence"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_absence_teacher_id", "absence", ["teacher_id"])


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

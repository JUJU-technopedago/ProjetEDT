"""Indisponibilités récurrentes des professeurs

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-06

Table ``weekly_unavailability`` : une ligne par plage hebdomadaire continue d'un professeur
(jour ISO 1–6, minutes 420–1320, multiples de 30), supprimée avec le professeur.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "weekly_unavailability",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_minute", sa.Integer(), nullable=False),
        sa.Column("end_minute", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "weekday BETWEEN 1 AND 6", name="ck_weekly_unavailability_weekday_range"
        ),
        sa.CheckConstraint(
            "start_minute >= 420 AND end_minute <= 1320 AND end_minute > start_minute",
            name="ck_weekly_unavailability_minutes_range",
        ),
        sa.CheckConstraint(
            "start_minute % 30 = 0 AND end_minute % 30 = 0",
            name="ck_weekly_unavailability_minutes_step",
        ),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_weekly_unavailability_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["teacher_id"],
            ["teacher.id"],
            name="fk_weekly_unavailability_teacher_id_teacher",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_weekly_unavailability"),
    )
    op.create_index(
        "ix_weekly_unavailability_teacher_id", "weekly_unavailability", ["teacher_id"]
    )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

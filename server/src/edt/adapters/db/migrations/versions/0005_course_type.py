"""Types de cours de l'établissement

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-05

Table ``course_type`` : nom unique par établissement (clé ``name_key`` sans casse ni
accents), jours ISO 1–6, horaires fixes en minutes, durée de session en semaines, volume
par groupe en minutes.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "course_type",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("name_key", sa.String(length=160), nullable=False),
        sa.Column("weekdays", sa.String(length=11), nullable=False),
        sa.Column("start_minute", sa.Integer(), nullable=False),
        sa.Column("end_minute", sa.Integer(), nullable=False),
        sa.Column("session_weeks", sa.Integer(), nullable=False),
        sa.Column("planned_minutes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_course_type_name_not_empty"),
        sa.CheckConstraint("length(weekdays) > 0", name="ck_course_type_weekdays_not_empty"),
        sa.CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute",
            name="ck_course_type_hours_range",
        ),
        sa.CheckConstraint(
            "session_weeks BETWEEN 1 AND 52", name="ck_course_type_session_weeks_range"
        ),
        sa.CheckConstraint(
            "planned_minutes BETWEEN 1 AND 60000", name="ck_course_type_planned_minutes_range"
        ),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_course_type_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_course_type"),
        sa.UniqueConstraint(
            "establishment_id", "name_key", name="uq_course_type_establishment_id"
        ),
        sqlite_autoincrement=True,
    )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

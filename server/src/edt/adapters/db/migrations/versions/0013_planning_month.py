"""Mois de planification et tables propres au mois

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-11

Story 3.1 (AD-18) : ``planning_month`` (un mois ``AAAA-MM`` par établissement), ``session``
(type de cours, nom et horaires figés, dates), ``month_teacher`` et ``month_unavailability``
(professeurs actifs copiés), ``month_holiday`` (jours fériés et jours travaillés effectifs du
mois). Tout est supprimé avec le mois ; ``session.course_type_id`` est mis à nul si le type
est supprimé ; un professeur copié dans un mois ne peut plus être supprimé.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Noms complets passés par ``op.f`` : sinon la convention de nommage préfixerait une
# seconde fois les contraintes CHECK (cf. la migration 0012).


def _establishment_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["establishment_id"],
        ["establishment.id"],
        name=op.f(f"fk_{table}_establishment_id_establishment"),
        ondelete="CASCADE",
    )


def _month_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["planning_month_id"],
        ["planning_month.id"],
        name=op.f(f"fk_{table}_planning_month_id_planning_month"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    op.create_table(
        "planning_month",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("month", sa.String(length=7), nullable=False),
        sa.Column("overtime_threshold_pct", sa.Integer(), nullable=False),
        sa.Column("manual_holidays", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("length(month) = 7", name=op.f("ck_planning_month_month_format")),
        sa.CheckConstraint(
            "overtime_threshold_pct BETWEEN 0 AND 100",
            name=op.f("ck_planning_month_overtime_threshold_pct_range"),
        ),
        _establishment_fk("planning_month"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_planning_month")),
        sa.UniqueConstraint(
            "establishment_id", "month", name=op.f("uq_planning_month_establishment_id")
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "session",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("planning_month_id", sa.Integer(), nullable=False),
        sa.Column("course_type_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("weekdays", sa.String(length=11), nullable=False),
        sa.Column("start_minute", sa.Integer(), nullable=False),
        sa.Column("end_minute", sa.Integer(), nullable=False),
        sa.Column("session_weeks", sa.Integer(), nullable=False),
        sa.Column("planned_minutes", sa.Integer(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name=op.f("ck_session_name_not_empty")),
        sa.CheckConstraint("length(weekdays) > 0", name=op.f("ck_session_weekdays_not_empty")),
        sa.CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute",
            name=op.f("ck_session_hours_range"),
        ),
        sa.CheckConstraint(
            "session_weeks BETWEEN 1 AND 52", name=op.f("ck_session_session_weeks_range")
        ),
        sa.CheckConstraint(
            "planned_minutes BETWEEN 1 AND 60000", name=op.f("ck_session_planned_minutes_range")
        ),
        sa.CheckConstraint("end_date >= start_date", name=op.f("ck_session_end_after_start")),
        _establishment_fk("session"),
        _month_fk("session"),
        sa.ForeignKeyConstraint(
            ["course_type_id"],
            ["course_type.id"],
            name=op.f("fk_session_course_type_id_course_type"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_session")),
        sa.UniqueConstraint(
            "planning_month_id", "course_type_id", name=op.f("uq_session_planning_month_id")
        ),
        sqlite_autoincrement=True,
    )
    op.create_table(
        "month_teacher",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("planning_month_id", sa.Integer(), nullable=False),
        sa.Column("teacher_id", sa.Integer(), nullable=False),
        sa.Column("present", sa.Boolean(), nullable=False),
        sa.Column("allowed_levels", sa.String(length=17), nullable=False),
        sa.Column("preferred_levels", sa.String(length=17), nullable=False),
        sa.Column("planned_minutes", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "length(allowed_levels) > 0", name=op.f("ck_month_teacher_allowed_levels_not_empty")
        ),
        sa.CheckConstraint(
            "planned_minutes BETWEEN 60 AND 12000",
            name=op.f("ck_month_teacher_planned_minutes_range"),
        ),
        _establishment_fk("month_teacher"),
        _month_fk("month_teacher"),
        sa.ForeignKeyConstraint(
            ["teacher_id"], ["teacher.id"], name=op.f("fk_month_teacher_teacher_id_teacher")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_month_teacher")),
        sa.UniqueConstraint(
            "planning_month_id", "teacher_id", name=op.f("uq_month_teacher_planning_month_id")
        ),
        sqlite_autoincrement=True,
    )
    op.create_index(
        op.f("ix_month_teacher_teacher_id"), "month_teacher", ["teacher_id"], unique=False
    )
    op.create_table(
        "month_unavailability",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("month_teacher_id", sa.Integer(), nullable=False),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_minute", sa.Integer(), nullable=False),
        sa.Column("end_minute", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "weekday BETWEEN 1 AND 6", name=op.f("ck_month_unavailability_weekday_range")
        ),
        sa.CheckConstraint(
            "start_minute >= 420 AND end_minute <= 1320 AND end_minute > start_minute",
            name=op.f("ck_month_unavailability_minutes_range"),
        ),
        sa.CheckConstraint(
            "start_minute % 30 = 0 AND end_minute % 30 = 0",
            name=op.f("ck_month_unavailability_minutes_step"),
        ),
        _establishment_fk("month_unavailability"),
        sa.ForeignKeyConstraint(
            ["month_teacher_id"],
            ["month_teacher.id"],
            name=op.f("fk_month_unavailability_month_teacher_id_month_teacher"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_month_unavailability")),
    )
    op.create_index(
        op.f("ix_month_unavailability_month_teacher_id"),
        "month_unavailability",
        ["month_teacher_id"],
        unique=False,
    )
    op.create_table(
        "month_holiday",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("planning_month_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "kind = 'workday' OR length(trim(name)) > 0",
            name=op.f("ck_month_holiday_name_not_empty"),
        ),
        sa.CheckConstraint(
            "kind IN ('holiday', 'workday')", name=op.f("ck_month_holiday_kind_known")
        ),
        _establishment_fk("month_holiday"),
        _month_fk("month_holiday"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_month_holiday")),
        sa.UniqueConstraint(
            "planning_month_id", "date", name=op.f("uq_month_holiday_planning_month_id")
        ),
    )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

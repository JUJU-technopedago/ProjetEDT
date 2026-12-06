"""Jours fériés : chargements, dates chargées, corrections

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06

Tables ``holiday_load`` (un chargement par établissement, pays, zone et année, avec la
source et la date de consultation), ``holiday`` (dates chargées, supprimées avec leur
chargement) et ``holiday_override`` (corrections manuelles, indexées par date et rangées
sous le pays et la zone de l'établissement).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "holiday_load",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("holiday_zone", sa.String(length=40), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("consulted_at", sa.DateTime(), nullable=False),
        sa.Column("failed_source", sa.String(length=40), nullable=True),
        sa.CheckConstraint("year BETWEEN 2000 AND 2100", name="ck_holiday_load_year_range"),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_holiday_load_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_holiday_load"),
        sa.UniqueConstraint(
            "establishment_id",
            "country_code",
            "holiday_zone",
            "year",
            name="uq_holiday_load_establishment_id",
        ),
    )
    op.create_table(
        "holiday",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("load_id", sa.Integer(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("estimated", sa.Boolean(), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_holiday_name_not_empty"),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_holiday_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["load_id"],
            ["holiday_load.id"],
            name="fk_holiday_load_id_holiday_load",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_holiday"),
        sa.UniqueConstraint("load_id", "date", name="uq_holiday_load_id"),
    )
    op.create_table(
        "holiday_override",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("holiday_zone", sa.String(length=40), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("manual", sa.Boolean(), nullable=False),
        sa.Column("action", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=True),
        sa.Column("new_date", sa.Date(), nullable=True),
        sa.CheckConstraint(
            "action IN ('add', 'delete', 'correct', 'confirm')",
            name="ck_holiday_override_action_known",
        ),
        sa.CheckConstraint("manual = (action = 'add')", name="ck_holiday_override_manual_is_add"),
        sa.CheckConstraint(
            "action NOT IN ('add', 'correct') OR length(trim(name)) > 0",
            name="ck_holiday_override_name_required",
        ),
        sa.CheckConstraint(
            "(action = 'correct') = (new_date IS NOT NULL)",
            name="ck_holiday_override_new_date_correct",
        ),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_holiday_override_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_holiday_override"),
        sa.UniqueConstraint(
            "establishment_id",
            "country_code",
            "holiday_zone",
            "manual",
            "date",
            name="uq_holiday_override_establishment_id",
        ),
    )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

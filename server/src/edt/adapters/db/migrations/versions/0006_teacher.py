"""Professeurs de l'établissement

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-05

Table ``teacher`` : prénom, NOM, niveaux autorisés et préférés (A1–C2), volume habituel
par mois en minutes, archivage. Aucun champ de coordonnées (NFR10).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "teacher",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.Column("first_name", sa.String(length=40), nullable=False),
        sa.Column("last_name", sa.String(length=40), nullable=False),
        sa.Column("allowed_levels", sa.String(length=17), nullable=False),
        sa.Column("preferred_levels", sa.String(length=17), nullable=False),
        sa.Column("planned_minutes", sa.Integer(), nullable=False),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "length(trim(first_name)) > 0", name="ck_teacher_first_name_not_empty"
        ),
        sa.CheckConstraint("length(trim(last_name)) > 0", name="ck_teacher_last_name_not_empty"),
        sa.CheckConstraint(
            "length(allowed_levels) > 0", name="ck_teacher_allowed_levels_not_empty"
        ),
        sa.CheckConstraint(
            "planned_minutes BETWEEN 60 AND 12000", name="ck_teacher_planned_minutes_range"
        ),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_teacher_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_teacher"),
        sqlite_autoincrement=True,
    )
    op.create_index("ix_teacher_establishment_id", "teacher", ["establishment_id"])


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

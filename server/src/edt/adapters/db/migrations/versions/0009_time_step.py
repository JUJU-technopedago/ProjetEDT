"""Pas de saisie des horaires de l'établissement (30 min ou 1 h)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06

Colonne ``time_step_minutes`` ajoutée à ``establishment`` ; les établissements existants
passent à 30 (valeur par défaut) : rien ne change pour eux.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("establishment") as batch:
        batch.add_column(
            sa.Column("time_step_minutes", sa.Integer(), server_default="30", nullable=False)
        )
        batch.create_check_constraint(
            op.f("ck_establishment_time_step_minutes_allowed"),
            "time_step_minutes IN (30, 60)",
        )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

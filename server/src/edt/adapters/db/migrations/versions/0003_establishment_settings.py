"""Réglages de l'établissement : pays, zone, seuil, logo

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-01

Colonnes ajoutées à ``establishment`` ; les lignes existantes sont conservées, non
réglées (pays nul), seuil à 0, sans logo, ``updated_at`` = ``created_at``.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("establishment") as batch:
        batch.add_column(sa.Column("country_code", sa.String(length=2), nullable=True))
        batch.add_column(sa.Column("holiday_zone", sa.String(length=40), nullable=True))
        batch.add_column(
            sa.Column(
                "overtime_threshold_pct", sa.Integer(), server_default="0", nullable=False
            )
        )
        batch.add_column(sa.Column("logo_png", sa.LargeBinary(), nullable=True))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=True))
    op.execute("UPDATE establishment SET updated_at = created_at")
    with op.batch_alter_table("establishment") as batch:
        batch.alter_column("updated_at", existing_type=sa.DateTime(), nullable=False)
        batch.create_check_constraint(
            op.f("ck_establishment_overtime_threshold_pct_range"),
            "overtime_threshold_pct BETWEEN 0 AND 100",
        )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

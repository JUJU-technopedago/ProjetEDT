"""Format de saisie des dates de l'établissement (JJ/MM/AAAA ou AAAA/MM/JJ)

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-09

Colonne ``date_input_format`` ajoutée à ``establishment`` ; les établissements existants
passent à ``DD/MM/YYYY`` (valeur par défaut). Seuls les champs de saisie de la SPA la
suivent : le serveur reçoit et renvoie toujours des dates ISO.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("establishment") as batch:
        batch.add_column(
            sa.Column(
                "date_input_format", sa.Text(), server_default="DD/MM/YYYY", nullable=False
            )
        )
        batch.create_check_constraint(
            op.f("ck_establishment_date_input_format_allowed"),
            "date_input_format IN ('DD/MM/YYYY', 'YYYY/MM/DD')",
        )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError

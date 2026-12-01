"""Établissements et rattachement des comptes

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-01

Aucun établissement ni rattachement n'est créé : l'exploitant lance
``edt create-establishment`` puis ``edt grant`` (cf. deploy/README.md).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "establishment",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_establishment_name_not_empty"),
        sa.PrimaryKeyConstraint("id", name="pk_establishment"),
    )
    op.create_table(
        "account_establishment",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("establishment_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["account.id"],
            name="fk_account_establishment_account_id_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["establishment_id"],
            ["establishment.id"],
            name="fk_account_establishment_establishment_id_establishment",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "account_id", "establishment_id", name="pk_account_establishment"
        ),
    )
    op.create_index(
        "ix_account_establishment_establishment_id",
        "account_establishment",
        ["establishment_id"],
    )


def downgrade() -> None:
    # Les migrations ne reviennent jamais en arrière : restaurer une sauvegarde.
    raise NotImplementedError
